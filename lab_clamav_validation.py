#!/usr/bin/env python3
"""CLI del Paso maestro 1: autorización explícita y estado de salida verificable."""
import argparse
import sys
from immune_local.clamav_validation import run_validation


def main(argv=None):
    parser = argparse.ArgumentParser(description='EICAR benigno y control, mediante el ClamAV local de IMMUNE.')
    parser.add_argument('--run', action='store_true', help='Autoriza analizar las dos muestras fijas, sin ejecutarlas.')
    parser.add_argument('--reports', default='reports', help='Carpeta padre para una corrida nueva; predeterminado: reports.')
    args = parser.parse_args(argv)
    if not args.run:
        parser.error('Añade --run para analizar EICAR benigno y el control.')
    print('EICAR benigno y control: análisis local; no ejecución ni eliminación.', flush=True)
    try:
        report, folder = run_validation(args.reports)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f'ERROR: no se completó o no se pudo guardar la validación: {exc}', file=sys.stderr)
        print('No hay una aprobación válida de esta ejecución.', file=sys.stderr)
        return 2
    for item in report['cases']:
        print(f"{item['case']}: {item['scan']['status']} | {item['verdict']} | {item['scan']['detail']}")
    print('Resultado:', report['status'])
    print('Informe visual:', folder / 'report.html')
    print('Evidencia:', folder / 'report.json')
    print('Auditoría:', folder / 'audit.jsonl')
    if report['status'] == 'passed':
        print('VERIFICADO: EICAR reconocido y control sin coincidencias en esta ejecución.')
        print('No certifica protección antivirus general ni zero-days.')
        return 0
    print('NO APROBADO: revisa el informe. No se ocultan errores ni se omite el motor.')
    return 1 if report['status'] == 'failed' else 2


if __name__ == '__main__':
    raise SystemExit(main())
