#!/usr/bin/env python3
"""Demostración con doble o dos consultas reales explícitas de una muestra benigna."""
import argparse
import hashlib
import html
import json
from pathlib import Path
import tempfile
from unittest.mock import patch
from immune_local.hypothesis_cache import cached_analyze
from immune_local.slm_profiles import PROFILES

SAMPLE='def compute(user_input):\n    return eval(user_input)\n'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',action='store_true');parser.add_argument('--config',type=Path)
    parser.add_argument('--reports',type=Path,default=Path('reports'))
    args=parser.parse_args();args.reports.mkdir(parents=True,exist_ok=True)
    folder=Path(tempfile.mkdtemp(prefix='hypothesis-cache-',dir=args.reports));cache=folder/'state/hypotheses_cache.sqlite3'
    report={'stage':'master_step_10_hypothesis_cache','mode':'real' if args.run else 'test_double',
            'samples_executed':False,'active_rules_changed':False,'zero_day_confirmed':False,
            'reasoning_validated':False,'temperature_measured':False,'ram_measured':False,
            'limitation':'Una respuesta reutilizada conserva su carácter no verificado. La caché guarda citas '
                         'y explicación en disco local privado; no autentica al productor. Se vuelven a leer '
                         'modelo y motor para comprobar huellas; no se garantiza tiempo o temperatura.'}
    if args.run:
        if not args.config:
            first=second={'status':'error','reason':'Indica --config para el modo real.'}
        else:
            first=cached_analyze(SAMPLE,args.config,cache)
            second=cached_analyze(SAMPLE,args.config,cache) if first.get('cache_status')=='miss_stored' else {'status':'not_run'}
    else:
        # Artefactos ficticios: nunca invocar un ejecutable ni descargar pesos.
        model=folder/'fake.gguf';model.write_bytes(b'modelo ficticio del laboratorio')
        engine=folder/'llama-completion';engine.write_text('doble no ejecutado');engine.chmod(0o700)
        sha=hashlib.sha256(model.read_bytes()).hexdigest();config=folder/'fake_config.json'
        config.write_text(json.dumps({'llama_cli':str(engine.resolve()),'model':str(model.resolve()),
                                     'model_sha256':sha,**PROFILES['cpu_small']}))
        result={'status':'candidate','model_sha256':sha,'response_format_valid':True,
                'review':{'decision':'review','findings':[{'line':2,'quote':'return eval(user_input)',
                'risk':'Revisión de ejecución dinámica','condition':'Comprobar origen de la entrada'}],'complete':True},
                'validation':'unverified_hypothesis','active_rules_changed':False,'zero_day_confirmed':False}
        with patch('immune_local.hypothesis_cache.analyze',return_value=result) as connector:
            first=cached_analyze(SAMPLE,config,cache)
            second=cached_analyze(SAMPLE,config,cache)
            report['test_double_calls']=connector.call_count
        report['real_engine_run']=False
    report['first']=first;report['second']=second
    report['status']='passed' if first.get('cache_status')=='miss_stored' and second.get('cache_status')=='hit' else 'not_validated'
    (folder/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    (folder/'report.html').write_text('<!doctype html><meta charset="utf-8"><title>IMMUNE Paso 10</title>'
        '<h1>IMMUNE · Paso 10 · Caché de hipótesis</h1><pre>'+html.escape(json.dumps(report,indent=2,ensure_ascii=False))+
        '</pre><p>Un hit no confirma seguridad ni valida el razonamiento.</p>',encoding='utf-8')
    print(json.dumps(report,indent=2,ensure_ascii=False));print('Informe visual:',folder/'report.html')
    print('Caché privada:',cache)
    return 0 if report['status']=='passed' else 1

if __name__=='__main__':raise SystemExit(main())
