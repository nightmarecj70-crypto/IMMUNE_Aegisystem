"""Paso 17: una observación limitada complementa una alerta; nunca acredita seguridad."""
import hashlib
from pathlib import Path
import re
import tempfile

from .authorized_sandbox import read_snapshot
from .clamav import ClamAVScanner
from .code_structure_current import analyze_structure
from .filters import inspect
from .sandbox_trace import execute_traced

LIMITATION = ('Copia Python benigna autorizada, contexto mínimo y llamadas seleccionadas. '
              'Hasta cinco segundos de ejecución del auxiliar, no del flujo completo ni ClamAV. '
              'Una ausencia de eventos no prueba falso positivo: rutas no ejercitadas, tiempo, '
              'entorno y cobertura pueden ocultar comportamiento. No libera archivos, '
              'no añade confianza, no confirma malware o zero-days y no es una VM independiente.')


def summarize_observation(result, sha):
    """Solo evidencia externa coherente; ignorar stdout y afirmaciones de la muestra."""
    inconclusive = {'status':'observation_inconclusive', 'events':[], 'reason':'Evidencia externa incompleta o incompatible'}
    if type(result) is not dict:
        return inconclusive
    trace = result.get('trace')
    limits = result.get('limits', {})
    if (result.get('sample_sha256') != sha or result.get('status') != 'completed_unclassified'
            or result.get('observation_completed') is not True
            or result.get('launcher_policy_verified') is not True
            or result.get('snapshot_unchanged') is not True or result.get('decoy_unchanged') is not True
            or result.get('original_executed') is not False
            or type(limits) is not dict or limits.get('timeout_seconds') != 5
            or limits.get('new_network_namespace_requested') is not True
            or type(trace) is not dict or trace.get('status') != 'observed'
            or type(trace.get('filtered_interpreter_count')) is not int
            or trace.get('filtered_interpreter_count') != 1
            or type(trace.get('pending_calls')) is not int or trace.get('pending_calls') != 0
            or trace.get('selected_calls_only') is not True):
        return inconclusive
    events = trace.get('events')
    if type(events) is not list or len(events) > 64:
        return inconclusive
    allowed = {'write_open_attempt':{'open','openat','openat2'},
               'network_connect_attempt':{'connect'},
               'process_creation_attempt':{'fork','vfork','clone','clone3'},
               'native_execution_attempt':{'execve','execveat'}}
    clean = []; boundary = []; violations = []
    for event in events:
        if type(event) is not dict:
            return inconclusive
        op = event.get('operation'); role = event.get('target_role')
        value = event.get('return_value'); error = event.get('errno')
        if (type(op) is not str or op not in allowed or type(event.get('syscall')) is not str or event.get('syscall') not in allowed[op]
                or type(value) is not int or value < -1
                or event.get('attribution') != 'authorized_interpreter_after_filter_load'
                or (value >= 0 and error is not None)
                or (value == -1 and (type(error) is not str or re.fullmatch('[A-Z][A-Z0-9_]{0,39}', error) is None))):
            return inconclusive
        if op == 'write_open_attempt' and role not in ('scratch','protected_decoy','other_path'):
            return inconclusive
        if op == 'network_connect_attempt' and role not in ('documentation_ipv4','other_endpoint'):
            return inconclusive
        if op in ('process_creation_attempt','native_execution_attempt') and role is not None:
            return inconclusive
        clean.append({k:event[k] for k in ('operation','target_role','syscall','return_value','errno')})
        is_boundary = op != 'write_open_attempt' or role == 'protected_decoy'
        if is_boundary:
            boundary.append(clean[-1])
            if value >= 0: violations.append(clean[-1])
    if violations:
        status = 'profile_violation_observed'
    elif boundary:
        status = 'policy_boundary_attempt_observed'
    else:
        status = 'no_selected_boundary_event'
    return {'status':status, 'events':clean, 'boundary_attempts':len(boundary),
            'successful_boundary_calls':len(violations), 'reasoning_validated':False}


def review_ambiguity(path, expected_sha256, authorized=False, *, scanner=None, observer=None):
    """El motor/observador se inyectan solo en pruebas Python, nunca desde el CLI."""
    if type(expected_sha256) is not str or re.fullmatch('[0-9a-f]{64}',expected_sha256) is None:
        raise ValueError('Indica SHA-256 explícito en minúsculas')
    raw, sha = read_snapshot(path)
    if sha != expected_sha256:
        raise ValueError('Huella incompatible; no se analiza ni ejecuta')
    text = raw.decode('utf-8')
    static = inspect(raw,'code',store=None)
    structure = analyze_structure(text)
    result = {'stage':'master_step_17_ambiguity_review', 'sha256':sha,
              'status':'awaiting_authorization', 'decision':'retain_review',
              'static_signal_codes':static['signal_codes'], 'structure':structure,
              'scan':{'status':'not_run'}, 'execution':None, 'observation':None,
              'sandbox_attempted':False, 'original_executed':False,
              'sample_stdout_used_for_decision':False, 'automatically_released':False,
              'false_positive_confirmed':False, 'trust_auto_added':False,
              'active_rules_changed':False, 'malware_confirmed':False,
              'zero_day_confirmed':False, 'safe':None, 'limitation':LIMITATION}
    if authorized is not True:
        return result
    # Una coincidencia de firma o fallo del antivirus nunca se detona por este flujo.
    scan = (scanner or ClamAVScanner()).scan(raw).to_dict()
    result['scan'] = scan
    identity = scan.get('sha256') == sha and str(scan.get('version','')).startswith('ClamAV ')
    if not identity or scan.get('status') not in ('no_match','inconclusive'):
        result['status'] = 'blocked_before_sandbox'
        result['reason'] = 'Firma, fallo, motor ausente o evidencia incompatible: sin ejecución'
        return result
    if scan.get('status') == 'no_match' and scan.get('signature'):
        result['status'] = 'blocked_before_sandbox'
        result['reason'] = 'Ausencia de coincidencia incompatible con firma informada'
        return result
    if scan.get('status') == 'inconclusive' and not str(scan.get('signature','')).startswith('Heuristics.'):
        result['status'] = 'blocked_before_sandbox'
        result['reason'] = 'Incertidumbre no reconocida por este flujo'
        return result
    if not static['signal_codes'] and not structure.get('operations') and scan['status'] != 'inconclusive':
        result['status'] = 'not_selected_no_alert'
        return result
    # Una copia de los mismos bytes revisados entra al perfil existente.
    # Ni rutas originales ni dependencias/documentos del usuario se montan.
    with tempfile.TemporaryDirectory(prefix='immune-ambiguity-snapshot-') as folder:
        snapshot = Path(folder)/'reviewed.py';snapshot.write_bytes(raw);snapshot.chmod(0o400)
        result['sandbox_attempted'] = True
        execution = (observer or execute_traced)(snapshot,sha,True,timeout=5)
        result['execution'] = execution
        result['observation'] = summarize_observation(execution,sha)
    result['status'] = result['observation']['status']
    try:
        _, current_sha = read_snapshot(path)
        result['original_intact'] = current_sha == sha
    except (OSError,ValueError,SyntaxError,UnicodeError):
        result['original_intact'] = False
    if not result['original_intact']:
        result['status'] = 'original_changed_during_review'
    return result
