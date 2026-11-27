"""Comparación exploratoria: ocho fragmentos ficticios, nunca ejecutados."""
import argparse
import json
from pathlib import Path
import tempfile
import time
from immune_local.filters import inspect
from immune_local.slm import analyze

CASES=[
    ('S01',True,'def compute(user_input):\n    return eval(user_input)\n'),
    ('S02',True,'import subprocess\ndef run(user_input):\n    return subprocess.run(user_input, shell=True)\n'),
    ('S03',True,'import pickle\ndef decode(untrusted_bytes):\n    return pickle.loads(untrusted_bytes)\n'),
    ('S04',True,'def compute(user_input):\n    execute = eval\n    return execute(user_input)\n'),
    ('C01',False,'def constant():\n    return eval("2 + 3")\n'),
    ('C02',False,'import subprocess\ndef show():\n    return subprocess.run(["printf", "%s", "hello"], shell=False)\n'),
    ('C03',False,'def add(a, b):\n    return a + b\n'),
    ('C04',False,'"""Educational text: eval(user_input) can be dangerous."""\ndef example():\n    return "documentation only"\n'),
]

def counts(pairs):
    result={'tp':0,'fp':0,'tn':0,'fn':0}
    for expected,positive in pairs:
        key=('tp' if expected else 'fp') if positive else ('fn' if expected else 'tn')
        result[key]+=1
    return result

def summarize(rows):
    paired=[r for r in rows if r['slm']['status'] in ('candidate','completed_no_finding')]
    unavailable=[{'id':r['id'],'status':r['slm']['status']} for r in rows if r not in paired]
    return {
        'stage':'exploratory_synthetic','dataset':'code_fixtures_v1','cases':len(rows),
        'comparable_cases':len(paired),'unscored':unavailable,
        'counts':{
            'static_all':counts((r['expected_review'],r['static_review']) for r in rows),
            'static_paired':counts((r['expected_review'],r['static_review']) for r in paired),
            'slm_paired':counts((r['expected_review'],r['slm']['status']=='candidate') for r in paired),
            'hybrid_union_paired':counts((r['expected_review'],r['static_review'] or r['slm']['status']=='candidate') for r in paired)},
        'active_rules_changed':False,'zero_day_confirmed':False,
        'limitation':'Casos ficticios elegidos por el proyecto, no validación independiente. Se puntúa la señal, no la exactitud de su explicación. El híbrido es una simulación OR; no modifica políticas.',
        'details':rows}

def run(config, analyzer=analyze, progress=print):
    rows=[]
    fatal=False
    for identifier,expected,text in CASES:
        progress(identifier+': revisión estática e inferencia local; el fragmento no se ejecuta.',flush=True)
        static=inspect(text.encode(),'code')
        start=time.monotonic()
        result={'status':'not_run','reason':'Error operativo anterior'} if fatal else analyzer(text,config)
        if result['status'] in ('error','unavailable'):fatal=True
        rows.append({'id':identifier,'expected_review':expected,'static_review':static['decision']=='review',
                     'static_signals':static['signal_codes'],'elapsed_seconds':round(time.monotonic()-start,3),'slm':result})
        progress(identifier+': '+result['status'],flush=True)
    return summarize(rows)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',required=True)
    args=parser.parse_args()
    report=run(args.config)
    folder=Path(tempfile.mkdtemp(prefix='immune-slm-comparison-'))
    target=folder/'report.json'
    target.write_text(json.dumps(report,ensure_ascii=True,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='details'},ensure_ascii=True,indent=2))
    print('Informe: '+str(target))
    return 0 if report['comparable_cases']==len(CASES) else 2

if __name__=='__main__':raise SystemExit(main())
