#!/usr/bin/env python3
"""Cuatro pruebas benignas: evaluar eventos externos, no stdout de la muestra."""
import argparse
import html
import json
from pathlib import Path
import tempfile
from immune_local.authorized_sandbox import read_snapshot
from immune_local.sandbox_trace import execute_traced, fixture_event_check
from lab_authorized_sandbox import FIXTURES


def main():
    parser = argparse.ArgumentParser(description='Paso 14: traza externa de cuatro pruebas benignas conocidas.')
    parser.add_argument('--execute-benign', action='store_true')
    parser.add_argument('--reports', type=Path, default=Path('reports'))
    args = parser.parse_args()
    if not args.execute_benign: parser.error('Requiere --execute-benign para ejecutar copias ficticias.')
    args.reports.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix='trace-master14-', dir=args.reports.resolve()))
    cases = []
    for case, text in FIXTURES.items():
        print('Observando externamente:', case, flush=True)
        path = folder / (case + '.py'); path.write_text(text, encoding='utf-8')
        _, digest = read_snapshot(path)
        result = execute_traced(path, digest, True)
        cases.append({'case': case, 'external_event_check_passed': fixture_event_check(case, result), 'result': result})
    report = {'stage': 'master_step_14_trace_demo',
              'status': 'passed_own_fixtures' if all(c['external_event_check_passed'] for c in cases) else 'not_validated',
              'cases': cases, 'sample_stdout_used_for_decision': False, 'raw_trace_retained': False,
              'trust_auto_added': False, 'active_rules_changed': False, 'malware_confirmed': False,
              'zero_day_confirmed': False, 'limitation': 'Cuatro pruebas propias; traza seleccionada, no clasificación general de malware ni prueba de seguridad.'}
    (folder / 'report.json').write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    (folder / 'report.html').write_text('<!doctype html><meta charset="utf-8"><title>IMMUNE Paso 14</title>'
        '<h1>IMMUNE · Paso 14 · Observación externa</h1><p>La decisión de estas pruebas usa eventos externos, no stdout. '
        'La observación no confirma malware ni seguridad.</p><pre>'
        + html.escape(json.dumps(report, indent=2, ensure_ascii=False)) + '</pre>', encoding='utf-8')
    print(json.dumps(report, indent=2, ensure_ascii=False)); print('Informe visual:', folder / 'report.html')
    print('Evidencia:', folder / 'report.json')
    return 0 if report['status'] == 'passed_own_fixtures' else 1

if __name__ == '__main__': raise SystemExit(main())
