#!/usr/bin/env python3
"""Evaluación estática del Paso 3; no importa ni ejecuta las muestras."""
import argparse
import json
from immune_local.calibration_audit import build_report,write_report

def main():
    parser=argparse.ArgumentParser(description='IMMUNE: calibración AST, Paso maestro 3.')
    parser.add_argument('--reports',default='reports')
    args=parser.parse_args()
    try:
        report=build_report();folder=write_report(report,args.reports)
    except (OSError,ValueError,TypeError,KeyError) as exc:
        print('ERROR:',exc);return 2
    summary={k:report[k] for k in ('stage','regression_check','analyzer_version','samples_executed',
                                 'slm_run','active_rules_changed','analyzer_changed','limitation')}
    summary['groups']={k:{key:value[key] for key in ('case_count','before','after','transitions')}
                       for k,value in report['groups'].items()}
    print(json.dumps(summary,ensure_ascii=False,indent=2))
    print('Informe visual:',folder/'report.html')
    print('Evidencia:',folder/'report.json')
    print('Evaluación completada; no certificación antivirus.')
    return 0 if report['regression_check']=='passed' else 1

if __name__=='__main__':raise SystemExit(main())
