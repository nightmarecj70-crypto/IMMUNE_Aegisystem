"""Comprobar cuatro controles benignos y conservar observaciones inconclusas."""
import argparse
import json
import os
from pathlib import Path
import tempfile
from immune_local import candidate40
from immune_local.integrated_lab import component
from immune_local.update_crypto39 import private_directory, write_new

ROOT = Path(__file__).resolve().parent

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', action='store_true')
    args = parser.parse_args(argv)
    if not args.run:
        print('Plan: cuatro controles benignos del sandbox; --run ejecuta copias aisladas. Sin motores ni 48 horas.')
        return 0
    if os.geteuid() == 0:
        print('Ejecuta desde tu usuario normal, sin sudo.')
        return 1
    # Comprobar fuentes antes de ejecutar; no reemplazar una congelación anterior.
    audit = candidate40.audit(ROOT)
    if audit['status'] != 'candidate_integrity_verified_commercial_blocked':
        print('Integridad no verificada. No se ejecutó el sandbox.')
        return 1
    os.umask(0o077)
    reports = private_directory(ROOT / 'reports')
    job = Path(tempfile.mkdtemp(prefix='tracecheck40r1-', dir=reports))
    try:
        result = component('sandbox', job, 1)
    except (OSError, ValueError, RuntimeError) as error:
        result = {'status': 'failed', 'error': type(error).__name__, 'detail': str(error)}
    # Un fallo conservado sigue siendo un fallo; no se repiten trabajos inciertos.
    report = {'stage': 'tracecheck40r1', 'result': result,
              'historical_failure_resolved': False, 'forty_eight_hours_completed': False,
              'commercial_release_ready': False, 'installed_services_modified': False}
    write_new(job / 'report.json', json.dumps(report, ensure_ascii=False, indent=2).encode())
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print('Evidencia:', job / 'report.json')
    return 0 if result.get('status') == 'passed' else 1

if __name__ == '__main__':
    raise SystemExit(main())
