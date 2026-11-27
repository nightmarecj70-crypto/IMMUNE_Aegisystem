"""Paso 21: informe local de arquitectura y prueba benigna opcional del filtro."""
import argparse
import html
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from immune_local.platform_audit import environment, inspect_binary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--engine', help='Ruta real al ejecutable llama-completion; solo inspección ELF.')
    parser.add_argument('--probe-filter', action='store_true', help='Ejecuta únicamente el auxiliar propio --probe.')
    args = parser.parse_args()
    report = {'stage': 'master_step_21_linux_portability', 'environment': environment(),
              'engine': {'status': 'not_requested'}, 'filter': {'status': 'not_run'},
              'arm_hardware_validated': False, 'samples_executed': False,
              'slm_run': False, 'active_rules_changed': False, 'zero_day_confirmed': False,
              'limitation': 'Linux x86-64/ARM64 little-endian. Cabecera ELF no verifica ISA ni dependencias. '
              'Dobles ARM no sustituyen hardware ARM. No valida Android, iOS, Windows ni protección general.'}
    problems = []
    if not report['environment']['target_supported']:
        problems.append('ABI del intérprete fuera de los perfiles admitidos.')
    if args.engine:
        try:
            report['engine'] = inspect_binary(args.engine, report['environment']['architecture'])
            if not report['engine']['header_compatible']: problems.append('Motor ELF de otra arquitectura.')
        except (OSError, ValueError) as error:
            report['engine'] = {'status': 'blocked', 'reason': str(error)}
            problems.append('No se pudo verificar la cabecera del motor.')
    if args.probe_filter and not problems:
        launcher = Path(__file__).resolve().parent / 'immune_local/sandbox_launcher.py'
        try:
            # El filtro se instala en este auxiliar, nunca en la terminal o el padre.
            result = subprocess.run([sys.executable, '-I', str(launcher), '--probe'],
                                    capture_output=True, timeout=8)
            try: evidence = json.loads(result.stdout)
            except (ValueError, UnicodeError): evidence = None
            valid = result.returncode == 0 and evidence == {'fork_denied': True, 'exec_denied': True}
            report['filter'] = {'status': 'verified_own_helper' if valid else 'blocked',
                                'exit_code': result.returncode, 'evidence': evidence,
                                'diagnostic': result.stderr[-2000:].decode('utf-8', 'replace')}
            if not valid: problems.append('El filtro no superó su control benigno.')
        except (OSError, subprocess.TimeoutExpired) as error:
            report['filter'] = {'status': 'blocked', 'reason': str(error)}
            problems.append('No se pudo completar el control del filtro.')
    report['errors'] = problems
    report['status'] = 'blocked' if problems else ('native_filter_verified' if args.probe_filter else 'audit_only')
    parent = Path(__file__).resolve().parent / 'reports'
    parent.mkdir(exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix='platform-master21-', dir=parent))
    text = json.dumps(report, ensure_ascii=False, indent=2)
    (folder / 'report.json').write_text(text, encoding='utf-8')
    (folder / 'report.html').write_text('<meta charset="utf-8"><h1>IMMUNE · Paso 21 · Linux x86/ARM</h1>'
        '<p>Validación nativa parcial; ARM requiere su propia ejecución.</p><pre>' + html.escape(text) + '</pre>', encoding='utf-8')
    print(text)
    print('Informe visual:', folder / 'report.html')
    return 1 if problems else 0

if __name__ == '__main__':
    raise SystemExit(main())
