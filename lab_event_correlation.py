#!/usr/bin/env python3
"""Demostración benigna o correlación de un trabajo de lotes ya terminado."""
import argparse
import html
import json
from pathlib import Path
import tempfile
from immune_local.batch_analysis import analyze_batch
from immune_local.event_correlation import correlate_job


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--job',type=Path)
    parser.add_argument('--reports',type=Path,default=Path('reports'))
    parser.add_argument('--distance-bytes',type=int,default=4096)
    args=parser.parse_args();args.reports.mkdir(parents=True,exist_ok=True)
    folder=Path(tempfile.mkdtemp(prefix='correlation-',dir=args.reports));job=args.job
    if job is None:
        job=folder/'source_job';job.mkdir(mode=0o700)
        # Texto propio de laboratorio, observado exclusivamente con AST.
        sample=job/'sample.py'
        sample.write_text('eval(user_input)\n'+'# padding\n'*12+
                          'import subprocess\nsubprocess.run(command, shell=True)\n',encoding='utf-8')
        control=job/'control.py';control.write_text('a=1\nb=2\n',encoding='utf-8')
        with (job/'windows.jsonl').open('x',encoding='utf-8') as output:
            summary=analyze_batch([sample,control],output,window_bytes=128,overlap_bytes=16,pause_seconds=0)
        (job/'result.json').write_text(json.dumps(summary),encoding='utf-8')
    try:
        report=correlate_job(job,args.distance_bytes)
        report['demo_source_created']=args.job is None
    except (OSError,ValueError) as exc:
        report={'stage':'master_step_09_event_correlation','status':'blocked','error':str(exc),
                'hypotheses':[],'active_rules_changed':False,'zero_day_confirmed':False,'samples_executed':False}
    (folder/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    (folder/'report.html').write_text('<!doctype html><meta charset="utf-8"><title>IMMUNE Paso 9</title>'
        '<h1>IMMUNE · Paso 9 · Correlación</h1><pre>'+html.escape(json.dumps(report,indent=2,ensure_ascii=False))+
        '</pre><p>Cercanía no demuestra flujo de datos ni una vulnerabilidad.</p>',encoding='utf-8')
    print(json.dumps(report,indent=2,ensure_ascii=False));print('Informe visual:',folder/'report.html')
    return 0 if report['status']=='completed' else 1

if __name__=='__main__':raise SystemExit(main())
