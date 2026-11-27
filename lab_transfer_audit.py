#!/usr/bin/env python3
"""Auditar el lote congelado; ninguna muestra se importa ni ejecuta."""
import argparse
import json
from immune_local.transfer_audit import build_report, write_report


def main():
    parser=argparse.ArgumentParser(description='Paso maestro 2: auditoría de 24 casos conocidos.')
    parser.add_argument('--reports',default='reports')
    args=parser.parse_args()
    try:
        report=build_report();folder=write_report(report,args.reports)
    except (OSError,ValueError,TypeError,KeyError) as exc:
        print('ERROR: no se completó la auditoría:',exc)
        return 2
    print(json.dumps({key:report[key] for key in (
        'stage','case_count','before','after','signal_transitions','analyzer_changed',
        'automatic_rule_promotion','samples_executed','slm_run','limitation')},ensure_ascii=False,indent=2))
    print('Informe visual:',folder/'report.html')
    print('Evidencia:',folder/'report.json')
    print('EVALUACIÓN COMPLETADA: revisar errores y cobertura parcial; no certificación de protección.')
    return 0


if __name__=='__main__':raise SystemExit(main())
