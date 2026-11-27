"""Recalcular evidencia de los ejemplos conocidos sin ejecutar el modelo."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
from immune_local.code_structure import analyze_structure,assess_evidence
from immune_local.slm_response import validate_response
from immune_local.filters import inspect
from lab_code_precision import CASES,ADDITIONAL,summarize

def recheck(report):
    cases={identifier:(label,text) for identifier,label,text in CASES+ADDITIONAL}
    rows=[];seen=set()
    for old in report['details']:
        identifier=old['id']
        if identifier not in cases or identifier in seen:raise ValueError('ID desconocido o duplicado')
        seen.add(identifier)
        label,text=cases[identifier]
        if old.get('sha256')!=hashlib.sha256(text.encode()).hexdigest():
            raise ValueError('El contenido de referencia no coincide para '+identifier)
        slm=old['slm']
        if slm['status'] in ('candidate','completed_no_finding','inconclusive'):
            parsed=validate_response(json.dumps(slm['review']),text)
            expected={'review':'candidate','no_finding':'completed_no_finding','insufficient_context':'inconclusive'}[parsed['decision']]
            if slm['status']!=expected:raise ValueError('Estado del SLM inconsistente')
        structure=analyze_structure(text)
        evidence=assess_evidence(text,slm,structure)
        row=dict(old)
        row.update(expected_review=label,structure=structure,evidence=evidence,
                   baseline_signal=inspect(text.encode(),'code')['decision']=='review',
                   structure_signal=True if structure['operations'] else None if structure['status']=='incomplete' else False,
                   slm_signal=True if slm['status']=='candidate' else False if slm['status']=='completed_no_finding' else None,
                   evidence_signal=True if evidence['status']=='operation_matched' else False if slm['status']=='completed_no_finding' else None)
        # Son tiempos del informe original, no de inferencias nuevas.
        rows.append(row)
    return {'stage':'evidence_recheck_no_inference','evidence_version':'0.3.1',
            'groups':{name:summarize([r for r in rows if r['id'].startswith(prefix)]) for name,prefix in [('regression',('S','C')),('additional',('N',))]},
            'details':rows,'active_rules_changed':False,'zero_day_confirmed':False,
            'limitation':'Mismos resultados locales, sin nueva inferencia. Tiempos copiados de la corrida original. Hashes de muestras no autentican al modelo ni la autoría del informe.'}

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('report',type=Path);args=parser.parse_args()
    try:
        with args.report.open('rb') as handle:data=handle.read(1024*1024+1)
        if len(data)>1024*1024:raise ValueError('Informe demasiado grande')
        result=recheck(json.loads(data))
        result['source_report_sha256']=hashlib.sha256(data).hexdigest()
        folder=Path(tempfile.mkdtemp(prefix='immune-evidence-recheck-'))
        target=folder/'report.json';target.write_text(json.dumps(result,ensure_ascii=True,indent=2))
        print(json.dumps({k:v for k,v in result.items() if k!='details'},ensure_ascii=True,indent=2))
        print('Informe nuevo: '+str(target))
        return 0
    except (OSError,ValueError,KeyError,TypeError) as exc:
        print('No se recalculó: '+str(exc));return 1

if __name__=='__main__':raise SystemExit(main())
