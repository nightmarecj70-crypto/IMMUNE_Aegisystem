"""Paso 37: controles propios por ABI; no instala software ni certifica ARM físico."""
import argparse
import hashlib
import html
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from immune_local.platform37 import Profile, capability_matrix, classify
from immune_local.platform_audit import inspect_binary

ROOT = Path(__file__).resolve().parent

def own_probe(name):
    # Lista cerrada: nunca ejecutar una ruta o código proporcionado por el usuario.
    commands = {
        'core': [sys.executable, '-I', str(ROOT / 'platform_worker37.py')],
        'filter': [sys.executable, '-I', str(ROOT / 'immune_local/sandbox_launcher.py'), '--probe'],
    }
    with tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as errors:
        result = subprocess.run(commands[name], stdin=subprocess.DEVNULL, stdout=output,
                                stderr=errors, timeout=15, check=False, shell=False,
                                env={'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8'})
        output.seek(0); errors.seek(0)
        raw = output.read(65537); diagnostic = errors.read(4097)
    if len(raw) > 65536 or len(diagnostic) > 4096:
        raise ValueError('Salida del auxiliar fuera de límites.')
    if result.returncode:
        raise ValueError('Auxiliar falló: ' + diagnostic.decode('utf-8', 'replace')[:500])
    return json.loads(raw)

def collect(run=False, engine=None, config=None, run_engines=False, folder=None):
    profile = Profile.current()
    report = {'stage': 'master_step_37_platform_readiness', 'status': 'plan_only',
              'matrix': capability_matrix(profile), 'checks': {}, 'engine_header': {'status': 'not_requested'},
              'native_engines': {'status': 'not_run'}, 'platform_suite_passed': False,
              'arm_hardware_validated': False, 'mobile_validated': False,
              'physical_hardware_authenticated': False, 'commercial_release_ready': False,
              'full_stack_48h_validated': False, 'step36d_status': 'pending_after_failed_runs',
              'active_rules_changed': False, 'trust_auto_added': False, 'slm_run': False,
              'malware_used': False, 'errors': [],
              'limitation': 'ABI informado por el intérprete. QEMU/VM no se excluyen ni se autentica hardware físico. '
              'Controles fijos no validan servicio instalado, navegador, eficacia, temperatura, móviles o 48h. '
              'ELF compatible no demuestra ISA ni bibliotecas compatibles.'}
    if not profile.eligible:
        report['status'] = 'unsupported_platform'
        return report
    if not run:
        return report
    if os.geteuid() == 0:
        raise ValueError('Usa el usuario normal, sin sudo.')
    if engine is not None:
        report['engine_header'] = inspect_binary(engine, profile.architecture)
        if not report['engine_header']['header_compatible']:
            report['status'] = 'blocked_or_failed'
            report['errors'].append('Motor de otra arquitectura; no se ejecutó.')
            return report
    try:
        checks = own_probe('core')
        if not isinstance(checks, dict) or set(checks) != {'ast', 'private_sqlite', 'local_socketpair'}:
            raise ValueError('Respuesta de auxiliar incompleta.')
        report['checks'] = checks
        evidence = own_probe('filter')
        report['checks']['seccomp_helper'] = {
            'status': 'passed' if isinstance(evidence, dict) and set(evidence) == {'fork_denied', 'exec_denied'} and all(value is True for value in evidence.values()) else 'failed',
            'evidence': evidence, 'scope': 'fixed_child_filter_only'}
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        report['errors'].append(type(exc).__name__ + ': ' + str(exc)[:700])
    report['status'] = classify(profile, report['checks'])
    report['platform_suite_passed'] = report['status'] in (
        'x86_fixed_checks_passed_arm_pending', 'reported_arm64_fixed_checks_passed_hardware_pending')
    if run_engines and report['platform_suite_passed']:
        from immune_local.slm import load_config
        from immune_local.integrated_lab import supervise
        # Revisar la cabecera antes de permitir el motor local indicado por la configuración.
        options = load_config(config)
        header = inspect_binary(Path(options['llama_cli']).resolve(strict=True), profile.architecture)
        report['engine_header'] = header
        if not header['header_compatible']:
            report['status'] = 'blocked_or_failed'; report['errors'].append('Motor SLM de otra arquitectura.')
            return report
        lane = folder / 'engines'; lane.mkdir(mode=0o700)
        combined = supervise(lane, ROOT / 'lab_integrated.py', 10, config, True)
        report['native_engines'] = {'status': combined['status'],
            'components': {key: value['status'] for key, value in combined['components'].items()},
            'detail_report': str(lane / 'report.json'), 'reasoning_validated': False}
        report['slm_run'] = combined['components'].get('slm', {}).get('result', {}).get('status') == 'candidate'
        if combined['status'] != 'completed_requested_fixtures':
            report['status'] = 'blocked_or_failed'
    return report

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', action='store_true', help='Ejecuta auxiliares benignos propios.')
    parser.add_argument('--engine', type=Path, help='Inspección ELF de una ruta real, sin ejecutarla.')
    parser.add_argument('--run-engines', action='store_true', help='Añade ClamAV, sandbox y SLM sobre controles fijos.')
    parser.add_argument('--config', type=Path)
    parser.add_argument('--reports', type=Path, default=ROOT / 'reports')
    args = parser.parse_args(argv)
    if args.run_engines and (not args.run or args.config is None):
        parser.error('--run-engines requiere --run y --config.')
    if args.run and not Profile.current().eligible:
        print(json.dumps(collect(), ensure_ascii=False, indent=2))
        return 1
    os.umask(0o077)
    folder = None
    try:
        if args.run:
            if os.geteuid() == 0:
                raise ValueError('Ejecutar sin sudo desde el usuario normal.')
            # Directorio de salida propio; no modificar estado existente del operador.
            parent = args.reports.absolute()
            if any(p.is_symlink() for p in (parent, *parent.parents)):
                raise ValueError('Salida con enlaces simbólicos rechazada.')
            parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            info = parent.stat()
            if info.st_uid != os.getuid() or info.st_mode & 0o022:
                raise ValueError('La salida debe pertenecer al usuario y no permitir escritura de terceros.')
            folder = Path(tempfile.mkdtemp(prefix='platform37-', dir=parent))
        began = time.monotonic()
        before = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                  for name in ('platform_worker37.py', 'lab_platform37.py', 'immune_local/platform37.py')}
        report = collect(args.run, args.engine, args.config, args.run_engines, folder)
        report['implementation_sha256'] = before
        report['implementation_unchanged'] = all(hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest for name, digest in before.items())
        if not report['implementation_unchanged']:
            report['status'] = 'blocked_or_failed'; report['errors'].append('Código del Paso37 modificado durante la prueba.')
        report['elapsed_seconds'] = round(time.monotonic() - began, 4)
        text = json.dumps(report, indent=2, ensure_ascii=False)
        if folder:
            from immune_local.clamav_validation import write_private
            write_private(folder / 'report.json', text)
            write_private(folder / 'report.html', '<!doctype html><meta charset="utf-8"><h1>IMMUNE · Paso 37</h1><pre>' + html.escape(text) + '</pre>')
        print(text)
        if folder: print('Evidencia:', folder / 'report.json')
        return 1 if report['status'] in ('blocked_or_failed', 'unsupported_platform') else 0
    except (OSError, ValueError) as exc:
        failure = {'status': 'blocked_or_failed', 'reason': str(exc)[:1000], 'commercial_release_ready': False}
        if folder:
            from immune_local.clamav_validation import write_private
            write_private(folder / 'failure.json', json.dumps(failure))
            print('Evidencia del fallo:', folder / 'failure.json')
        print(json.dumps(failure, ensure_ascii=False)); return 1

if __name__ == '__main__':
    raise SystemExit(main())
