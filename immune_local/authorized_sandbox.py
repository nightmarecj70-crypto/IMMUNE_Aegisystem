"""Contexto mínimo para scripts Python benignos autorizados por huella."""
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile
import time
from .runtime import bounded_run, sandbox_probe

MAX_SOURCE = 65536
POLICY = {'process_creation_denied': True, 'native_exec_denied': True,
          'no_new_privs': True, 'filter_loaded': True}


def read_snapshot(path):
    path = Path(path).absolute()
    if any(p.is_symlink() for p in (path, *path.parents)): raise ValueError('No se admiten enlaces simbólicos.')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_SOURCE:
            raise ValueError('Selecciona un archivo regular de hasta 64 KiB.')
        with os.fdopen(fd, 'rb', closefd=False) as source: raw = source.read(MAX_SOURCE + 1)
        after = os.fstat(fd); current = path.stat()
        stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        if len(raw) > MAX_SOURCE or stamp(before) != stamp(after) or stamp(after) != stamp(current):
            raise ValueError('Archivo cambiado o demasiado grande.')
        text = raw.decode('utf-8'); ast.parse(text)
        return raw, hashlib.sha256(raw).hexdigest()
    finally: os.close(fd)


def build_argv(snapshot, launcher, decoy):
    args = ['/usr/bin/bwrap', '--unshare-all', '--unshare-user', '--unshare-pid', '--unshare-net',
            '--die-with-parent', '--new-session', '--cap-drop', 'ALL', '--clearenv',
            '--setenv', 'PATH', '/usr/bin:/bin', '--setenv', 'LANG', 'C.UTF-8', '--setenv', 'HOME', '/tmp']
    for name in ('/usr', '/bin', '/lib', '/lib64'):
        if Path(name).exists(): args += ['--ro-bind', name, name]
    args += ['--proc', '/proc', '--dev', '/dev', '--size', '16777216', '--tmpfs', '/tmp',
             '--size', '16777216', '--tmpfs', '/work',
             '--dir', '/input', '--dir', '/protected',
             '--ro-bind', str(snapshot), '/input/sample.py',
             '--ro-bind', str(launcher), '/input/launcher.py',
             '--ro-bind', str(decoy), '/protected/decoy.txt', '--remount-ro', '/dev', '--remount-ro', '/', '--chdir', '/work',
             '--', '/usr/bin/python3', '-I', '-S', '/input/launcher.py', '/input/sample.py']
    return args


def execute_authorized(path, expected_sha256, authorized=False, timeout=5, *, runner=None):
    if authorized is not True: raise ValueError('Requiere --execute-benign y revisión previa del archivo.')
    if not isinstance(expected_sha256, str) or not re.fullmatch('[0-9a-f]{64}', expected_sha256):
        raise ValueError('Se requiere SHA-256 explícito en minúsculas.')
    if type(timeout) is not int or not 1 <= timeout <= 8: raise ValueError('Plazo: 1..8 segundos.')
    raw, digest = read_snapshot(path)
    if digest != expected_sha256: raise ValueError('La huella no coincide: no se ejecuta nada.')
    result = {'stage': 'master_step_13_authorized_sandbox', 'status': 'incomplete',
              'sample_sha256': digest, 'original_executed': False, 'snapshot_execution_attempted': False,
              'scope': 'authorized_benign_python_single_process_minimal_context',
              'trust_auto_added': False, 'active_rules_changed': False, 'malware_confirmed': False,
              'zero_day_confirmed': False, 'safe': None,
              'limits': {'timeout_seconds': timeout, 'virtual_memory_mb': 256,
                         'combined_output_bytes': 8192, 'file_size_per_file_bytes': 1048576, 'tmpfs_bytes_per_mount': 16777216,
                         'new_network_namespace_requested': True},
              'limitation': 'Copia Python autorizada, contexto ficticio mínimo, sin dependencias del usuario. '
                            'Kernel compartido y filtro de denegación parcial; no aislamiento de VM ni certificación frente a malware. '
                            'Finalizar sin incidentes no añade confianza ni confirma seguridad.'}
    start = time.monotonic()
    probe = sandbox_probe()
    if not probe['available']:
        result.update(status='unavailable', reason=probe['detail'][:500]); return result
    try:
        with tempfile.TemporaryDirectory(prefix='immune-authorized-') as folder:
            root = Path(folder); snapshot = root / 'sample.py'; launcher = root / 'launcher.py'; decoy = root / 'decoy.txt'
            snapshot.write_bytes(raw); snapshot.chmod(0o400)
            launcher.write_bytes(Path(__file__).with_name('sandbox_launcher.py').read_bytes()); launcher.chmod(0o400)
            expected = b'datos ficticios protegidos\n'; decoy.write_bytes(expected); decoy.chmod(0o400)
            result['launcher_sha256'] = hashlib.sha256(launcher.read_bytes()).hexdigest()
            result['snapshot_execution_attempted'] = True
            # Inyección interna de monitor; el perfil y la autorización permanecen intactos.
            selected_runner = bounded_run if runner is None else runner
            code, out, err = selected_runner(build_argv(snapshot, launcher, decoy), timeout=timeout,
                                        memory_mb=256, output_limit=8192, separate_stderr=True)
            result['worker_exit_code'] = code
            first, separator, untrusted = out.partition('\n')
            try: policy = json.loads(first.removeprefix('IMMUNE_POLICY:')) if first.startswith('IMMUNE_POLICY:') else None
            except ValueError: policy = None
            result['launcher_policy_verified'] = bool(separator) and policy == POLICY
            result['untrusted_sample_stdout'] = untrusted if result['launcher_policy_verified'] else ''
            result['diagnostic'] = err[-1000:]
            result['decoy_unchanged'] = decoy.read_bytes() == expected
            result['snapshot_unchanged'] = snapshot.read_bytes() == raw
            if not result['decoy_unchanged'] or not result['snapshot_unchanged']:
                result['status'] = 'containment_failed'
            elif code == 0 and result['launcher_policy_verified']:
                result['status'] = 'completed_unclassified'
            else: result.update(status='execution_error', reason='launcher_or_sample_failed')
    except TimeoutError:
        result.update(status='timeout', reason='process_group_terminated_by_supervisor')
    except (OSError, ValueError) as exc:
        result.update(status='incomplete', reason=type(exc).__name__)
    result['elapsed_seconds'] = round(time.monotonic() - start, 4)
    return result
