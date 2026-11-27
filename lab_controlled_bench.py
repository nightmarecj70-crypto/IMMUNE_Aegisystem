#!/usr/bin/env python3
"""HTML ficticio, EICAR y llamadas benignas aisladas: métricas distintas, sin malware real."""
import argparse
import hashlib
import html
import json
import os
from pathlib import Path
import tempfile

from immune_local.clamav_validation import write_private
from immune_local.controlled_bench import evaluate_social,summarize_boundaries,combined_status,antivirus_metrics,load_dataset,dataset_unchanged,LIMITATION
from lab_av_retention import run_demo as av_demo
from lab_ambiguity_review import run_demo as sandbox_demo,FIXTURES

DATASET=Path(__file__).parent/'examples/social_cases_step19.json'


def run_bench(folder,authorized=False):
    dataset,sha=load_dataset(DATASET)
    social=evaluate_social(dataset)
    report={'stage':'master_step_19_controlled_bench','status':'static_only',
            'dataset_sha256':sha,'social':social,'antivirus':{'status':'not_run'},
            'sandbox':{'status':'not_run'},'boundary_metrics':None,
            'malware_real_used':False,'originals_executed':False,'deletion_exercised':False,
            'active_rules_changed':False,'trust_auto_added':False,'zero_day_confirmed':False,
            'protection_certified':False,'limitation':LIMITATION}
    if authorized is True:
        av_folder=folder/'antivirus';av_folder.mkdir(mode=0o700)
        sandbox_folder=folder/'sandbox';sandbox_folder.mkdir(mode=0o700)
        # Reutilizar motores ya comprobados; no introducir otra decisión antivirus.
        print('Analizando EICAR y control con ClamAV...',flush=True)
        report['antivirus']=av_demo(av_folder)
        report['antivirus_metrics']=antivirus_metrics(report['antivirus'])
        print('Observando tres copias benignas en el sandbox...',flush=True)
        report['sandbox']=sandbox_demo(sandbox_folder,True)
        report['boundary_metrics']=summarize_boundaries(report['sandbox'],FIXTURES)
        report['status']=combined_status(social,report['antivirus'],report['boundary_metrics'])
    report['dataset_file_unchanged']=dataset_unchanged(DATASET,sha)
    if not report['dataset_file_unchanged']:report['status']='not_validated'
    return report


def render(report):
    return ('<!doctype html><html lang="es"><meta charset="utf-8">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; base-uri \'none\'; form-action \'none\'">'
            '<title>IMMUNE · Paso 19</title><h1>IMMUNE · Paso 19 · Banco controlado</h1>'
            '<p>Una señal no es un bloqueo. Una retención de copia no bloquea el original. Las denegaciones del sandbox son hechos distintos.</p>'
            '<pre>'+html.escape(json.dumps(report,ensure_ascii=False,indent=2))+'</pre></html>')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute-benign',action='store_true')
    parser.add_argument('--reports',default='reports')
    args=parser.parse_args()
    if os.getuid()==0:parser.error('Usuario normal, sin sudo')
    parent=Path(args.reports);parent.mkdir(parents=True,exist_ok=True)
    folder=Path(tempfile.mkdtemp(prefix='controlled-bench-master19-',dir=parent)).absolute()
    try:report=run_bench(folder,args.execute_benign)
    except (OSError,ValueError,SyntaxError,UnicodeError) as exc:
        report={'stage':'master_step_19_controlled_bench','status':'not_validated','error':str(exc),
                'active_rules_changed':False,'trust_auto_added':False,'protection_certified':False}
    write_private(folder/'report.json',json.dumps(report,ensure_ascii=False,indent=2))
    write_private(folder/'report.html',render(report))
    print(json.dumps(report,ensure_ascii=False,indent=2))
    print('Informe visual:',folder/'report.html');print('Evidencia:',folder/'report.json')
    return 1 if report['status']=='not_validated' else 0

if __name__=='__main__':raise SystemExit(main())
