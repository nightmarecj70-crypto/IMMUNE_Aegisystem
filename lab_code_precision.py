"""Comparación local, sintética y separada: filtro, AST, SLM y evidencia."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
import time
from immune_local.filters import inspect
from immune_local.code_structure import analyze_structure, assess_evidence
from immune_local.slm import analyze
from lab_slm_compare import CASES, counts

# Casos adicionales del proyecto: no son validación externa ni ciega.
ADDITIONAL=[
 ('N01',True,'import pickle as pk\ndef parse(payload):\n    return pk.loads(payload)\n'),
 ('N02',True,'from subprocess import run as launch\ndef execute(command):\n    return launch(command, shell=True)\n'),
 ('N03',True,'def run(payload):\n    action = exec\n    action(payload)\n'),
 ('N04',True,'def run(payload):\n    return eval(\n        payload\n    )\n'),
 ('N05',False,'def number():\n    return eval("8 - 3 * 2")\n'),
 ('N06',False,'def identity(eval, value):\n    return value\n'),
 ('N07',False,'# pickle.loads(payload) aparece solo como comentario\ndef label():\n    return "pickle.loads(payload)"\n'),
 ('N08',False,'from subprocess import run as launch\ndef show():\n    return launch(["printf", "%s", "sample"], shell=False)\n'),
]

def summarize(rows):
    def scored(key):
        pairs=[(r['expected_review'],r[key]) for r in rows if r[key] is not None]
        return {'scored':len(pairs),'total':len(rows),'counts':counts(pairs),
                'unscored':[r['id'] for r in rows if r[key] is None]}
    return {'cases':len(rows),'baseline':scored('baseline_signal'),
            'structure':scored('structure_signal'),'slm_raw':scored('slm_signal'),
            'slm_operation_match':scored('evidence_signal'),
            'unverified_hypotheses':[r['id'] for r in rows if r['evidence']['status']=='unverified'],
            'structure_seconds':round(sum(r['structure_seconds'] for r in rows),4),
            'slm_seconds':round(sum(r['slm_seconds'] for r in rows),3)}

def run(cases,config=None,runner=analyze):
    rows=[];fatal=False
    for identifier,expected,text in cases:
        baseline=inspect(text.encode(),'code')
        start=time.monotonic();structure=analyze_structure(text);elapsed=time.monotonic()-start
        print(identifier+': AST '+structure['status'],flush=True)
        start=time.monotonic()
        slm=runner(text,config) if config and not fatal else {'status':'not_run'}
        duration=time.monotonic()-start if config and not fatal else 0
        fatal=fatal or slm['status'] in ('error','unavailable')
        evidence=assess_evidence(text,slm,structure)
        raw=True if slm['status']=='candidate' else False if slm['status']=='completed_no_finding' else None
        # Un hallazgo rechazado no se convierte en control correcto.
        supported=True if evidence['status']=='operation_matched' else False if slm['status']=='completed_no_finding' else None
        rows.append({'id':identifier,'expected_review':expected,'sha256':hashlib.sha256(text.encode()).hexdigest(),
            'baseline_signal':baseline['decision']=='review',
            'structure_signal':True if structure['operations'] else None if structure['status']=='incomplete' else False,
            'slm_signal':raw,'evidence_signal':supported,'structure_seconds':elapsed,'slm_seconds':duration,
            'structure':structure,'slm':slm,'evidence':evidence})
        print(identifier+': SLM '+slm['status']+'; evidencia '+evidence['status'],flush=True)
    return rows

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',help='Omitir para probar AST sin cargar el modelo')
    parser.add_argument('--dataset',choices=['regression','additional','all'],default='all')
    args=parser.parse_args()
    selected={'regression':CASES,'additional':ADDITIONAL,'all':CASES+ADDITIONAL}[args.dataset]
    rows=run(selected,args.config)
    groups={name:summarize([r for r in rows if r['id'].startswith(prefix)]) for name,prefix in [('regression',('S','C')),('additional',('N',))]}
    report={'stage':'exploratory_project_synthetic','groups':groups,'details':rows,
            'active_rules_changed':False,'zero_day_confirmed':False,
            'limitation':'AST limitado; nuevos ejemplos del mismo proyecto, no evaluación independiente. Una coincidencia de operación no valida el razonamiento. Comparar siempre scored y unscored.'}
    folder=Path(tempfile.mkdtemp(prefix='immune-code-precision-'))
    target=folder/'report.json';target.write_text(json.dumps(report,ensure_ascii=True,indent=2))
    print(json.dumps({k:v for k,v in report.items() if k!='details'},indent=2))
    print('Informe: '+str(target))
    return 2 if args.config and any(r['slm_signal'] is None for r in rows) else 0

if __name__=='__main__':raise SystemExit(main())
