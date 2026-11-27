"""Auditar candidata sin motores, red, instalación ni ejecuciones de48h."""
import argparse
import html
import json
import os
from pathlib import Path
import tempfile
from immune_local import candidate40
from immune_local.update_crypto39 import private_directory,write_new

ROOT=Path(__file__).resolve().parent

def render(report):
    # Escapar también los mensajes de error y los datos aportados por el operador.
    payload=html.escape(json.dumps(report,ensure_ascii=False,indent=2))
    return ('<!doctype html><html lang="es"><meta charset="utf-8"><title>IMMUNE Paso40</title>'
        '<style>body{font:16px system-ui;max-width:1000px;margin:2em auto;padding:1em}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style>'
        '<h1>IMMUNE · Paso40 · Candidata de laboratorio</h1>'
        '<p>Integridad local y brechas pendientes. No habilita comercialización.</p><pre>'+payload+'</pre></html>')

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',action='store_true')
    parser.add_argument('--long-run-report',type=Path)
    parser.add_argument('--config',type=Path)
    args=parser.parse_args(argv)
    if args.config and not args.long_run_report:parser.error('--config requiere --long-run-report.')
    if not args.run:
        print('Plan40: verificar fuentes, firmas y ocho brechas. Sin motores ni trabajos48h. Usa --run.');return 0
    os.umask(0o077)
    try:
        result=candidate40.audit(ROOT,args.long_run_report,args.config)
    except (OSError,ValueError,KeyError,TypeError) as exc:
        result={'stage':'master_step_40_candidate_audit','status':'blocked','commercial_release_ready':False,
            'error':type(exc).__name__,'detail':str(exc),'samples_executed':False,'installed_services_modified':False}
    # Solo se crean informes nuevos en el directorio privado propio; no sobrescribir otros.
    reports=private_directory(ROOT/'reports')
    job=Path(tempfile.mkdtemp(prefix='candidate40-',dir=reports))
    write_new(job/'report.json',json.dumps(result,ensure_ascii=False,indent=2).encode())
    write_new(job/'report.html',render(result).encode())
    print(json.dumps(result,ensure_ascii=False,indent=2))
    print('Evidencia:',job/'report.json');print('Informe visual:',job/'report.html')
    receipt=result.get('long_run_review',{}).get('status','not_supplied')
    return 0 if result['status']=='candidate_integrity_verified_commercial_blocked' and receipt in ('not_supplied','local_periodic_receipt_fields_consistent') else 1

if __name__=='__main__':
    try:raise SystemExit(main())
    except (OSError,ValueError) as exc:print('ERROR:',str(exc));raise SystemExit(1)
