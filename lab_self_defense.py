#!/usr/bin/env python3
"""Auditoría y laboratorio optativo con auxiliares propios, sin instalar servicios."""
import argparse
import html
import json
import os
import subprocess
from pathlib import Path
import tempfile
from immune_local.self_defense_audit import run_lab,service_template_audit,LIMITATION
from immune_local.clamav_validation import write_private


def render(report):
    return ('<!doctype html><html lang="es"><meta charset="utf-8">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; base-uri \'none\'; form-action \'none\'">'
            '<title>IMMUNE · Paso 20</title><h1>IMMUNE · Paso 20 · Autoprotección local</h1>'
            '<p>Endurecimiento parcial. El mismo usuario puede terminar el auxiliar; no hay resistencia a root.</p><pre>'+
            html.escape(json.dumps(report,ensure_ascii=False,indent=2))+'</pre></html>')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute-benign',action='store_true',help='Autoriza auxiliares ficticios y terminar solo uno de ellos con SIGTERM')
    parser.add_argument('--reports',default='reports');args=parser.parse_args()
    if os.getuid()==0:parser.error('Usa tu usuario normal, sin sudo')
    parent=Path(args.reports);parent.mkdir(parents=True,exist_ok=True)
    folder=Path(tempfile.mkdtemp(prefix='self-defense-master20-',dir=parent)).absolute()
    try:
        if args.execute_benign:report=run_lab(folder)
        else:report={'stage':'master_step_20_self_defense_audit','status':'template_only',
                     'service_template':service_template_audit(Path(__file__).parent/'deploy/immune-local.service'),
                     'helpers_started':False,'service_installed':False,'limitation':LIMITATION}
    except (OSError,ValueError,TimeoutError,subprocess.TimeoutExpired) as exc:
        report={'stage':'master_step_20_self_defense_lab','status':'not_validated','error':str(exc),
                'service_installed':False,'root_resistant':False}
    write_private(folder/'report.json',json.dumps(report,ensure_ascii=False,indent=2))
    write_private(folder/'report.html',render(report))
    print(json.dumps(report,ensure_ascii=False,indent=2));print('Informe visual:',folder/'report.html')
    print('Evidencia:',folder/'report.json')
    return 1 if report['status']=='not_validated' else 0

if __name__=='__main__':raise SystemExit(main())
