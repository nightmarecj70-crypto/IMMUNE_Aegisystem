#!/usr/bin/env python3
"""Paso 4: carga AST benigna, monitor de recursos e informe local."""
import argparse
import json
from immune_local.resource_lab import run_lab,worker,validate_parameters
from immune_local.resource_monitor import write_report

def main():
    parser=argparse.ArgumentParser(description='IMMUNE: medición local acotada de CPU, RAM y sensores.')
    parser.add_argument('--duration',type=float,default=30,help='Carga: 1 a 300 segundos; predeterminado 30.')
    parser.add_argument('--idle',type=float,default=3,help='Reposo: 0.3 a 10 segundos; predeterminado 3.')
    parser.add_argument('--interval',type=float,default=.5,help='Muestreo: 0.05 a 5 segundos.')
    parser.add_argument('--rate',type=float,default=25,help='Pases objetivo por segundo: 1 a 100; 24 casos por pase.')
    parser.add_argument('--reports',default='reports')
    parser.add_argument('--worker',action='store_true',help=argparse.SUPPRESS)
    args=parser.parse_args()
    try:validate_parameters(args.duration,args.idle,args.interval,args.rate)
    except ValueError as exc:parser.error(str(exc))
    if args.worker:
        worker(args.duration,args.idle,args.rate);return 0
    print('IMMUNE · medición local: reposo y carga AST fija; no se ejecutan las muestras.',flush=True)
    print('Duración prevista:',args.idle+args.duration,'segundos. Ctrl+C cancela y guarda evidencia parcial.',flush=True)
    report=run_lab(args.duration,args.idle,args.interval,args.rate)
    folder=write_report(report,args.reports)
    print(json.dumps({key:report[key] for key in ('status','summary','temperature','worker_result','errors','limitation')},
                     ensure_ascii=False,indent=2))
    print('Informe visual:',folder/'report.html');print('Evidencia:',folder/'report.json')
    return 0 if report['status']=='completed' else 130 if report['status']=='cancelled' else 1

if __name__=='__main__':raise SystemExit(main())
