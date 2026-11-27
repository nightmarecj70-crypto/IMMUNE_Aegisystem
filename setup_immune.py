#!/usr/bin/env python3
"""Preparación de usuario, diagnóstico y verificación local del Paso 5."""
import argparse
import json
from immune_local.local_setup import run_setup,write_setup_report

def main():
    p=argparse.ArgumentParser(description='IMMUNE: instalar el entorno local sin sudo ni descarga de modelos.')
    p.add_argument('action',choices=['check','prepare','verify'])
    p.add_argument('--venv');p.add_argument('--state');p.add_argument('--reports',default='reports')
    args=p.parse_args()
    report=run_setup(args.action,args.venv,args.state)
    folder=write_setup_report(report,args.reports)
    print(json.dumps(report,ensure_ascii=True,indent=2))
    print('Informe visual:',folder/'report.html');print('Evidencia:',folder/'report.json')
    return 1 if report['status']=='blocked' else 0

if __name__=='__main__':raise SystemExit(main())
