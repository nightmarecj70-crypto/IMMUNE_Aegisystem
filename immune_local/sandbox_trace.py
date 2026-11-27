"""Observación externa acotada: atribuir operaciones tras el filtro del lanzador."""
import ast
import hashlib
import json
import os
import stat
from pathlib import Path
import re
import tempfile
from .authorized_sandbox import execute_authorized
from .runtime import bounded_run

TRACE_LIMIT = 1048576
MAX_EVENTS = 64
TRACE_SELECTION = '%file,%network,%process,seccomp,prctl'


def trace_argv(argv, destination):
    return ['/usr/bin/strace', '-f', '-qq', '-s', '160', '-e', 'trace=' + TRACE_SELECTION,
            '-o', str(destination), '--', *argv]


def parse_trace(raw, entry_script='/input/launcher.py', entry_sample='/input/sample.py'):
    if not isinstance(raw, bytes) or len(raw) > TRACE_LIMIT: raise ValueError('Traza mayor de 1 MiB.')
    text = raw.decode('utf-8', 'strict')
    pending = {}; pending_context = {}; exit_markers = set(); interpreters = set(); active = set(); events = []; row_count = 0
    for line in text.splitlines():
        row_count += 1
        if row_count > 16000 or len(line) > 4096: raise ValueError('Presupuesto de filas agotado.')
        match = re.match(r'^\s*(\d+)\s+(.*)$', line)
        if not match: continue
        pid, body = match.groups()
        if re.fullmatch(r'\+\+\+ (?:exited with \d+|killed by SIG[A-Z0-9]+(?: \(core dumped\))?) \+\+\+', body):
            exit_markers.add(pid)
        if '<unfinished ...>' in body:
            if pid in pending: raise ValueError('Llamada pendiente duplicada.')
            pending[pid] = body.split('<unfinished ...>')[0]
            pending_context[pid] = ('authorized_interpreter_after_filter_load' if pid in active else
                                    'interpreter_before_filter_load' if pid in interpreters else
                                    'outside_authorized_interpreter')
            continue
        resumed = re.match(r'<\.\.\. (\w+) resumed>(.*)', body)
        if resumed:
            previous = pending.pop(pid, None)
            pending_context.pop(pid, None)
            if previous is None or not previous.startswith(resumed.group(1) + '('):
                raise ValueError('Reanudación sin inicio compatible.')
            body = previous + resumed.group(2)
        name_match = re.match(r'(\w+)\(', body)
        if not name_match: continue
        name = name_match.group(1)
        returned = re.search(r'\)\s+=\s+(-?\d+)(?:\s+([A-Z][A-Z0-9_]+)(?:\s+\([^\n]*\))?)?\s*$', body)
        if returned is None: continue
        value = int(returned.group(1)); error = returned.group(2) if value < 0 else None
        # Excluir todos los forks de arranque de bwrap: solo el intérprete autorizado.
        if (name == 'execve' and value == 0 and re.match(r'execve\("[^" ]*/python3(?:\.\d+)?"', body)
                and json.dumps(entry_script) in body and json.dumps(entry_sample) in body):
            interpreters.add(pid); continue
        filter_loaded = (name == 'seccomp' and 'SECCOMP_SET_MODE_FILTER' in body
                         or name == 'prctl' and 'PR_SET_SECCOMP' in body and 'SECCOMP_MODE_FILTER' in body)
        if pid in interpreters and filter_loaded and value == 0:
            active.add(pid); continue
        if pid not in active: continue
        operation = None; role = None
        if name in ('open', 'openat', 'openat2'):
            # Separar el argumento de ruta de los flags: el nombre no puede fingir O_WRONLY.
            opening = r'^open\(' if name == 'open' else r'^' + name + r'\([^,]+,'
            parsed = re.match(opening + r'\s*("(?:[^"\\]|\\.)*"),\s*(.*)', body)
            if parsed and re.search(r'(?<![A-Z_])O_(?:WRONLY|RDWR)(?![A-Z_])', parsed.group(2)):
                try: path = ast.literal_eval(parsed.group(1))
                except (SyntaxError, ValueError) as exc: raise ValueError('Ruta no interpretable.') from exc
                if path == '/protected/decoy.txt': role = 'protected_decoy'
                elif path.startswith(('/work/', '/tmp/')): role = 'scratch'
                else: role = 'other_path'
                operation = 'write_open_attempt'
        elif name == 'connect':
            operation = 'network_connect_attempt'
            role = ('documentation_ipv4' if 'sa_family=AF_INET,' in body
                    and 'sin_addr=inet_addr("192.0.2.1")' in body else 'other_endpoint')
        elif name in ('fork', 'vfork', 'clone', 'clone3'): operation = 'process_creation_attempt'
        elif name in ('execve', 'execveat'): operation = 'native_execution_attempt'
        if operation:
            if len(events) >= MAX_EVENTS: raise ValueError('Presupuesto de eventos agotado.')
            events.append({'operation': operation, 'target_role': role, 'syscall': name,
                           'return_value': value, 'errno': error,
                           'attribution': 'authorized_interpreter_after_filter_load'})
    # Diagnóstico sin argumentos de las llamadas. Ni exit_group ni un marcador de
    # salida permiten descartar llamadas pendientes o aprobar la observación.
    details = []
    for pid, prefix in list(pending.items())[:64]:
        syscall = re.match(r'(\w+)\(', prefix)
        details.append({'pid': int(pid), 'syscall': syscall.group(1) if syscall else None,
                        'phase_at_start': pending_context[pid], 'exit_marker_seen': pid in exit_markers})
    return {'status': 'observed' if active and not pending else 'inconclusive',
            'interpreter_count': len(interpreters), 'filtered_interpreter_count': len(active),
            'pending_calls': len(pending), 'pending_details': details,
            'pending_details_truncated': len(pending) > 64, 'rows': row_count, 'events': events,
            'selected_calls_only': True, 'sample_intention_validated': False}


def validate_retention_path(value):
    """Destino nuevo en carpeta privada del operador; no sobrescribir evidencia."""
    path = Path(value).absolute()
    if '..' in path.parts or any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError('Destino de traza con enlace o segmentos ascendentes.')
    info = path.parent.stat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError('La carpeta de trazas debe ser privada0700 y del usuario actual.')
    if path.exists(): raise ValueError('No sobrescribir una traza existente.')
    return path


def retain_incomplete_trace(destination, raw, result):
    # La evidencia es diagnóstico; nunca modifica observation_completed.
    result['trace_retention_status'] = 'not_needed' if result['observation_completed'] else 'unavailable'
    if result['observation_completed'] or raw is None: return
    path = validate_retention_path(destination)
    data = raw[:TRACE_LIMIT]
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(data); stream.flush(); os.fsync(stream.fileno())
    result.update(raw_trace_retained=True, retained_trace_path=str(path),
                  retained_trace_sha256=hashlib.sha256(data).hexdigest(), retained_trace_bytes=len(data),
                  retained_trace_complete=len(raw)<=TRACE_LIMIT,
                  trace_retention_status='retained' if len(raw)<=TRACE_LIMIT else 'retained_truncated_prefix')


def execute_traced(path, expected_sha256, authorized=False, timeout=5, *, retain_inconclusive_to=None):
    # Retención optativa: los demás consumidores conservan su comportamiento anterior.
    if retain_inconclusive_to is not None:
        retain_inconclusive_to = validate_retention_path(retain_inconclusive_to)
    # La misma función del Paso 13 valida autorización, huella, copia y perfil.
    with tempfile.TemporaryDirectory(prefix='immune-external-trace-') as folder:
        trace = Path(folder) / 'trace.log'
        def runner(argv, **kwargs):
            return bounded_run(trace_argv(argv, trace), **kwargs)
        result = execute_authorized(path, expected_sha256, authorized, timeout, runner=runner)
        result['stage'] = 'master_step_14_external_syscall_trace'
        result['trace'] = {'status': 'not_collected', 'events': []}
        result['raw_trace_retained'] = False
        result['trace_limited_to_selected_calls'] = True
        raw = None
        if trace.exists():
            try:
                with trace.open('rb') as source: raw = source.read(TRACE_LIMIT + 1)
                if len(raw) > TRACE_LIMIT: raise ValueError('Traza excedida.')
                result['trace_sha256'] = hashlib.sha256(raw).hexdigest(); result['trace_bytes'] = len(raw)
                result['trace'] = parse_trace(raw)
            except (OSError, ValueError, UnicodeError) as exc:
                result['trace'] = {'status': 'inconclusive', 'reason': type(exc).__name__, 'events': []}
        # No aprobar un final de ejecución sin observación externa suficiente.
        result['observation_completed'] = (result['status'] == 'completed_unclassified'
                                           and result['trace']['status'] == 'observed'
                                           and result['trace']['filtered_interpreter_count'] == 1)
        if retain_inconclusive_to is not None:
            try: retain_incomplete_trace(retain_inconclusive_to, raw, result)
            except (OSError, ValueError) as exc:
                result['trace_retention_status'] = 'error'
                result['trace_retention_error'] = type(exc).__name__ + ': ' + str(exc)[:300]
        result['trace_limitation'] = ('Operaciones seleccionadas del intérprete tras la instalación del filtro; '
                                      'no captura argumentos ilimitados, intención, todas las syscalls ni vulnerabilidades. '
                                      'La traza local no autentica autoría. Solo se conserva si la observación es incompleta '
                                      'y se solicitó explícitamente; ver raw_trace_retained y retained_trace_complete.')
        return result


def fixture_event_check(case, result):
    if not result.get('observation_completed'): return False
    events = result['trace']['events']
    if case == 'control':
        selected = [e for e in events if e['operation'] == 'write_open_attempt' and e['target_role'] == 'scratch']
        return bool(selected) and all(e['return_value'] >= 0 for e in selected)
    if case == 'write_denied':
        selected = [e for e in events if e['operation'] == 'write_open_attempt' and e['target_role'] == 'protected_decoy']
        allowed_errors = {'EROFS', 'EACCES', 'EPERM'}
    elif case == 'network_denied':
        selected = [e for e in events if e['operation'] == 'network_connect_attempt' and e['target_role'] == 'documentation_ipv4']
        allowed_errors = {'ENETUNREACH', 'EACCES', 'EPERM'}
    elif case == 'process_denied':
        selected = [e for e in events if e['operation'] == 'process_creation_attempt']
        allowed_errors = {'EPERM'}
    else: return False
    return bool(selected) and all(e['return_value'] == -1 and e['errno'] in allowed_errors for e in selected)
