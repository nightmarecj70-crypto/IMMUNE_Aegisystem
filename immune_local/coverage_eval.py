"""Evaluación de cobertura sin ejecutar muestras ni cargar el SLM."""
import hashlib
import html
import json
import time
from .code_structure import analyze_structure

LABELS={'review','control','ambiguous'}

def validate_cases(value):
    if not isinstance(value,dict) or set(value)!={'dataset','cases'}:
        raise ValueError('Se requieren dataset y cases')
    if not isinstance(value['dataset'],str) or not 1<=len(value['dataset'])<=100:
        raise ValueError('Nombre de dataset inválido')
    cases=value['cases']
    if not isinstance(cases,list) or not 1<=len(cases)<=100:
        raise ValueError('Se requieren de 1 a 100 casos')
    seen=set()
    for case in cases:
        if not isinstance(case,dict) or set(case)!={'id','label','code','reason'}:
            raise ValueError('Cada caso requiere id, label, code y reason')
        if not isinstance(case['id'],str) or not 1<=len(case['id'])<=40 or case['id'] in seen:
            raise ValueError('ID inválido o duplicado')
        seen.add(case['id'])
        if not isinstance(case['label'],str) or case['label'] not in LABELS:raise ValueError('Etiqueta inválida')
        if not isinstance(case['code'],str) or not 1<=len(case['code'].encode('utf-8'))<=12000:
            raise ValueError('Código vacío o mayor de 12000 bytes')
        if not isinstance(case['reason'],str) or not 1<=len(case['reason'])<=500:
            raise ValueError('Motivo de etiqueta inválido')
    return value

def summarize(rows):
    counts={'tp':0,'fp':0,'tn':0,'fn':0}
    pending={'review':0,'control':0,'ambiguous':0}
    for row in rows:
        if row['label']=='ambiguous' or row['partial']:
            pending[row['label']]+=1;continue
        key=('tp' if row['label']=='review' else 'fp') if row['signal'] else ('fn' if row['label']=='review' else 'tn')
        counts[key]+=1
    positives=[r for r in rows if r['label']=='review']
    return {'total':len(rows),'scored_conclusive_labeled':sum(counts.values()),
            'counts_conclusive_only':counts,'excluded_by_label':pending,
            'partial_cases':sum(r['partial'] for r in rows),
            'signals_with_partial_coverage':sum(r['signal'] and r['partial'] for r in rows),
            'review_cases_with_any_signal':{'numerator':sum(r['signal'] for r in positives),'denominator':len(positives)},
            'silent_misses':[r['id'] for r in rows if r['label']=='review' and not r['signal'] and not r['partial']],
            'false_alarms':[r['id'] for r in rows if r['label']=='control' and r['signal']],
            'total_seconds':round(sum(r['elapsed_seconds'] for r in rows),6)}

def evaluate(dataset, analyzer=analyze_structure):
    validate_cases(dataset)
    rows=[]
    for case in dataset['cases']:
        start=time.monotonic();result=analyzer(case['code']);elapsed=time.monotonic()-start
        # Un review con limitations tampoco es una revisión completa.
        partial=result['status']=='incomplete' or bool(result.get('limitations'))
        rows.append({'id':case['id'],'label':case['label'],'label_reason':case['reason'],
                     'sha256':hashlib.sha256(case['code'].encode()).hexdigest(),
                     'signal':bool(result['operations']),'partial':partial,
                     'elapsed_seconds':elapsed,'analysis':result})
    return {'stage':'coverage_evaluation_synthetic','dataset':dataset['dataset'],
            'summary':summarize(rows),'details':rows,
            'slm_run':False,'samples_executed':False,'active_rules_changed':False,
            'zero_day_confirmed':False,
            'limitation':'Etiquetas del proyecto o del operador sin verificación independiente. Cobertura declarada por el analizador, no garantía de exhaustividad. No equivale a eficacia antivirus.'}

def render_html(report):
    escape=lambda value:html.escape(str(value),quote=True)
    rows=''.join('<tr><td>'+escape(r['id'])+'</td><td>'+escape(r['label'])+'</td><td>'+('Sí' if r['signal'] else 'No')+'</td><td>'+('Parcial' if r['partial'] else 'Sin límite declarado')+'</td><td>'+escape(', '.join(r['analysis'].get('limitations',[])))+'</td><td>'+escape(r['label_reason'])+'</td></tr>' for r in report['details'])
    return '''<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>IMMUNE · cobertura</title>
<style>body{font:16px system-ui;margin:32px auto;max-width:1100px;padding:0 20px;background:#101925;color:#e8edf3}h1{color:#7bddd1}table{border-collapse:collapse;width:100%}td,th{padding:12px;border:1px solid #405066;text-align:left}pre{white-space:pre-wrap;background:#1b2939;padding:18px}.scroll{overflow:auto}</style>
<h1>IMMUNE · evaluación de cobertura</h1><p>''' +escape(report['dataset'])+'''</p><p>Las muestras no se ejecutaron. No se cargó el modelo. Una ausencia de señales no significa seguridad. Los motivos son textos históricos del lote congelado, no una descripción del analizador actual.</p><pre>'''+escape(json.dumps(report['summary'],ensure_ascii=False,indent=2))+'''</pre><div class="scroll"><table><thead><tr><th>Caso</th><th>Etiqueta</th><th>Señal</th><th>Cobertura</th><th>Límites</th><th>Motivo histórico de la etiqueta</th></tr></thead><tbody>'''+rows+'''</tbody></table></div><p>'''+escape(report['limitation'])+'</p></html>'
