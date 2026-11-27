"""Comparación reproducible Paso 5/Paso 6 sobre el mismo conjunto sin cambiar etiquetas."""
import hashlib
import html
import json
from pathlib import Path
import tempfile
from immune_local.coverage_eval import evaluate,render_html
from immune_local.baseline_step5 import analyze_structure as previous
from immune_local.baseline_step6 import analyze_structure as current

def compare(dataset):
    before=evaluate(dataset,previous);after=evaluate(dataset,current)
    transitions=[]
    for old,new in zip(before['details'],after['details']):
        if (old['signal'],old['partial'])!=(new['signal'],new['partial']):
            transitions.append({'id':new['id'],'label':new['label'],
                                'before':{'signal':old['signal'],'partial':old['partial']},
                                'after':{'signal':new['signal'],'partial':new['partial']}})
    return before,after,transitions

def main():
    root=Path(__file__).parent
    raw=(root/'examples/coverage_cases_v1.json').read_bytes()
    before,after,transitions=compare(json.loads(raw))
    report={'stage':'paired_project_synthetic','dataset_sha256':hashlib.sha256(raw).hexdigest(),
            'before':before['summary'],'after':after['summary'],'transitions':transitions,
            'slm_run':False,'samples_executed':False,'active_rules_changed':False,
            'limitation':'Mismo lote conocido del proyecto; no validación independiente. Mejora del analizador determinista, no del SLM.'}
    reports=root/'reports';reports.mkdir(exist_ok=True)
    folder=Path(tempfile.mkdtemp(prefix='branches-',dir=reports))
    for name,value in [('before',before),('after',after),('comparison',report)]:
        (folder/(name+'.json')).write_text(json.dumps(value,ensure_ascii=True,indent=2))
    columns=['tp','fp','tn','fn']
    cells=''.join('<tr><td>'+key+'</td><td>'+str(before['summary']['counts_conclusive_only'][key])+'</td><td>'+str(after['summary']['counts_conclusive_only'][key])+'</td></tr>' for key in columns)
    comparison='<h2>Antes y después · mismo lote</h2><table><tr><th>Recuento</th><th>Paso 5</th><th>Paso 6</th></tr>'+cells+'</table><p>Solo casos etiquetados sin límites declarados. No equivale a protección real.</p><pre>'+html.escape(json.dumps(transitions,ensure_ascii=False,indent=2))+'</pre>'
    comparison += '<p>Señales en casos review: '+str(before['summary']['review_cases_with_any_signal'])+' → '+str(after['summary']['review_cases_with_any_signal'])+'</p><p>Señales con cobertura parcial: '+str(before['summary']['signals_with_partial_coverage'])+' → '+str(after['summary']['signals_with_partial_coverage'])+'</p>'
    visual=render_html(after).replace('<h1>IMMUNE · evaluación de cobertura</h1>','<h1>IMMUNE · Paso 6</h1>'+comparison)
    (folder/'report.html').write_text(visual,encoding='utf-8')
    print(json.dumps(report,ensure_ascii=True,indent=2))
    print('Informe visual del Paso 6: '+str(folder/'report.html'))
    print('Comparación: '+str(folder/'comparison.json'))
    return 0

if __name__=='__main__':raise SystemExit(main())
