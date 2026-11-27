#!/usr/bin/env python3
"""Plan de perfiles o inferencia real explícita sobre la muestra benigna del proyecto."""
import argparse
import html
import json
from pathlib import Path
import tempfile
from immune_local.slm_profiles import PROFILES
from immune_local.slm import analyze,load_config


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',type=Path)
    parser.add_argument('--run',action='store_true')
    parser.add_argument('--reports',type=Path,default=Path('reports'))
    args=parser.parse_args()
    report={'stage':'master_step_08_slm_profile','status':'plan_only','profiles':PROFILES,
            'real_engine_requested':args.run,'real_inference_validated':False,
            'quality_validated':False,'temperature_measured':False,'ram_measured':False,
            'active_rules_changed':False,'zero_day_confirmed':False,
            'limitation':'Perfiles y límites solicitados; no garantía de RAM, temperatura, calidad o detección. '
                         'GGUF y su huella no autentican al autor ni validan todos los tensores.'}
    if args.run:
        try:
            if not args.config:raise ValueError('Indica --config antes de ejecutar el modelo.')
            config=load_config(args.config)
            if 'context_tokens' not in config:raise ValueError('Para esta prueba usa configuración del Paso 8.')
            sample=(Path(__file__).parent/'examples/code_sample.txt').read_text(encoding='utf-8')
            result=analyze(sample,args.config)
            report['result']=result
            report['real_inference_validated']=result.get('response_format_valid') is True
            report['status']='response_validated' if report['real_inference_validated'] else 'not_validated'
        except (OSError,ValueError) as exc:
            report['status']='not_validated';report['error']=str(exc)
    args.reports.mkdir(parents=True,exist_ok=True)
    folder=Path(tempfile.mkdtemp(prefix='slm-profile-',dir=args.reports))
    (folder/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    (folder/'report.html').write_text('<!doctype html><meta charset="utf-8"><title>IMMUNE Paso 8</title>'
        '<h1>IMMUNE · Paso 8 · Perfiles SLM</h1><pre>'+html.escape(json.dumps(report,indent=2,ensure_ascii=False))+
        '</pre><p>Respuesta con formato válido no confirma su razonamiento.</p>',encoding='utf-8')
    print(json.dumps(report,indent=2,ensure_ascii=False));print('Informe visual:',folder/'report.html')
    return 1 if report['status']=='not_validated' else 0

if __name__=='__main__':raise SystemExit(main())
