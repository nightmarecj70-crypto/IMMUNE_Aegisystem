#!/usr/bin/env python3
"""Laboratorio fijo EICAR/control: análisis y copias reversibles, jamás ejecución."""
import argparse
import hashlib
import html
import json
import os
from pathlib import Path
import tempfile

from immune_local.av_retention import RetentionVault, evaluate
from immune_local.clamav_validation import EICAR, CONTROL, write_private


def run_demo(folder, scanner=None):
    """scanner inyectable solo en pruebas; el CLI siempre usa ClamAV real."""
    folder = Path(folder)
    vault = RetentionVault(folder / 'state')
    report = {'stage':'master_step_16_fixed_demo', 'status':'blocked', 'cases':[],
              'measurement':'real_clamav' if scanner is None else 'test_double',
              'samples_executed':False, 'originals_preserved':True,
              'deletion_exercised':False, 'trust_auto_added':False, 'active_rules_changed':False,
              'zero_day_confirmed':False,
              'limitation':'EICAR y control fijos, no malware real ni eficacia general. Retener una copia no impide usar el original.'}
    try:
        for name, data in (('control', CONTROL), ('eicar', EICAR)):
            original = folder / (name + '.txt')
            write_private(original, data.decode('ascii'))
            result = evaluate(original.read_bytes(), vault, scanner=scanner)
            item = {'case':name, 'result':result, 'passed':False}
            intact = original.read_bytes() == data
            if name == 'control':
                item['passed'] = intact and result['decision'] == 'no_match_no_clearance'
            elif (result['decision'] == 'signature_snapshot_retained' and
                  'eicar' in result['scan']['signature'].lower()):
                retention = result['retention']
                restored = vault.restore_copy(retention['id'])
                item['restoration'] = restored
                item['passed'] = (intact and Path(restored['path']).read_bytes() == data and
                                  (vault.root / 'retained16' / retention['id']).read_bytes() == data)
            item['original_intact'] = intact
            report['originals_preserved'] &= intact
            report['cases'].append(item)
        report['inventory'] = vault.inventory()
        report['status'] = 'passed_fixed_fixtures' if all(x['passed'] for x in report['cases']) else 'blocked'
        return report
    finally:
        vault.close()


def render(report):
    return ('<!doctype html><html lang="es"><meta charset="utf-8">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; base-uri \'none\'; form-action \'none\'">'
            '<title>IMMUNE · Paso 16</title><h1>IMMUNE · Paso 16 · Retención reversible</h1>'
            '<p>No ejecuta muestras ni borra originales. Una copia retenida no bloquea el original.</p><pre>' +
            html.escape(json.dumps(report, ensure_ascii=False, indent=2)) + '</pre></html>')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reports', default='reports')
    args = parser.parse_args()
    if os.getuid() == 0:
        parser.error('Ejecuta como usuario normal, sin sudo')
    parent = Path(args.reports)
    parent.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix='av-retention-master16-', dir=parent)).absolute()
    try:
        report = run_demo(folder)
    except (OSError, ValueError) as exc:
        report = {'stage':'master_step_16_fixed_demo', 'status':'blocked',
                  'error':str(exc), 'samples_executed':False, 'deletion_exercised':False}
    write_private(folder / 'report.json', json.dumps(report, ensure_ascii=False, indent=2))
    write_private(folder / 'report.html', render(report))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print('Informe visual:', folder / 'report.html')
    print('Evidencia:', folder / 'report.json')
    return 0 if report['status'] == 'passed_fixed_fixtures' else 1


if __name__ == '__main__':
    raise SystemExit(main())
