"""Comparación de 24 casos conocidos, sin cambiar muestras ni etiquetas."""
import hashlib
import html
import json
from pathlib import Path
import platform
import tempfile
from .code_structure import analyze_structure as before_analyzer
from .code_structure_step02 import analyze_structure as after_analyzer, ANALYZER_VERSION
from .coverage_eval import evaluate
from .clamav_validation import write_private

ROOT = Path(__file__).resolve().parents[1]
DATASET_SHA256 = 'd3a8ee25d6cb281a75407236483f2057a294b2135eb1eee1352f43e55aa0c086'
BASELINE_SHA256 = 'cf42b35e82d90c7f2a94dd31d45be5993a14be4a0332fa0a3332949d14e5c968'
NOTES = {
 'V01':'Alias local de eval: se conserva la señal.',
 'V02':'Alias importado de subprocess con shell: se conserva la señal.',
 'V03':'Alias de pickle: se conserva la señal, sin establecer confianza de bytes.',
 'V04':'Rama condicional: señal conservada, flujo aún no resuelto.',
 'V05':'Antes se omitía try. Ahora se recorren sus secciones; ruta de excepción no resuelta.',
 'V06':'Antes se omitía la comprensión. Ahora se recorren iterable, filtros y expresión con ámbito local.',
 'V07':'Antes os.system no era una operación reconocida. Ahora genera revisión de uso de shell.',
 'V08':'Antes builtins.eval no se normalizaba a eval. Ahora se reconoce también mediante alias.',
 'V09':'Señal en método conservada; despacho de clases aún no resuelto.',
 'V10':'Se conserva la revisión del valor por defecto keyword-only.',
 'K01':'La aritmética fija propagada no genera señal; no es aprobación general de eval.',
 'K02':'Lista fija con shell=False: se conserva el resultado del control.',
 'K03':'Falsa alarma conocida: shell=True sigue generando revisión aunque este comando fijo sea benigno.',
 'K04':'Callback que oculta eval: no se atribuye al builtin; identidad de llamada desconocida.',
 'K05':'Documentación literal: no se trata como llamada ejecutable.',
 'K06':'Rama aritmética: sin señal, flujo parcial.',
 'K07':'Método aritmético: sin señal, despacho parcial.',
 'K08':'Comprensión aritmética: sin señal; ahora recorrida, pero su flujo sigue siendo parcial.',
 'K09':'Falsa alarma conocida: división literal fuera del subconjunto aritmético aceptado.',
 'K10':'Falsa alarma conocida: el recorrido conservador aún observa una llamada bajo if False.',
 'U01':'Objeto codec desconocido: no se inventa identidad pickle.',
 'U02':'Ejecutable/argumentos variables con shell=False: señal, intención no determinada.',
 'U03':'Callback desconocido: identidad sin resolver.',
 'U04':'Pickle reconocido; el contrato de confianza de los bytes sigue sin conocerse.',
}
LIMITATION = ('Mismos 24 casos conocidos del proyecto: regresión dirigida, no evaluación ciega ni '
              'independiente. Una señal solicita revisión; no equivale a malware o zero-day confirmado. '
              'Cobertura parcial y ambigüedad se conservan. El SLM no se ejecuta ni aprende en este paso.')


def accounting(details):
    # Contar todos los casos: una exclusión estadística no puede ocultar una omisión.
    return {label: {
        'total': sum(r['label']==label for r in details),
        'with_signal': [r['id'] for r in details if r['label']==label and r['signal']],
        'without_signal': [r['id'] for r in details if r['label']==label and not r['signal']],
        'partial': [r['id'] for r in details if r['label']==label and r['partial']],
    } for label in ('review','control','ambiguous')}


def build_report(root=ROOT):
    raw=(root/'examples/transfer_cases_v1.json').read_bytes()
    baseline=(root/'immune_local/code_structure.py').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=DATASET_SHA256:
        raise ValueError('El conjunto congelado de 24 casos cambió; comparación cancelada.')
    if hashlib.sha256(baseline).hexdigest()!=BASELINE_SHA256:
        raise ValueError('El analizador de referencia cambió; comparación cancelada.')
    dataset=json.loads(raw)
    if len(dataset['cases'])!=24 or {c['id'] for c in dataset['cases']}!=set(NOTES):
        raise ValueError('Identificadores de auditoría incompatibles.')
    before=evaluate(dataset,analyzer=before_analyzer)
    after=evaluate(dataset,analyzer=after_analyzer)
    rows=[]
    for old,new in zip(before['details'],after['details']):
        rows.append({'id':old['id'],'label':old['label'],'sample_sha256':old['sha256'],
                     'note':NOTES[old['id']], 'before':old, 'after':new,
                     'signal_changed':old['signal']!=new['signal'],
                     'limitations_changed':old['analysis']['limitations']!=new['analysis']['limitations']})
    return {'stage':'master_step_02_known_project_regression','evaluation_completed':True,
        'dataset':dataset['dataset'],'dataset_sha256':DATASET_SHA256,'case_count':24,
        'analyzer_version':ANALYZER_VERSION,'analyzer_changed':True,
        'automatic_rule_promotion':False,'samples_executed':False,'slm_run':False,
        'protection_certified':False,'independent_validation':False,'zero_day_confirmed':False,
        'before':{'summary':before['summary'],'all_cases':accounting(before['details'])},
        'after':{'summary':after['summary'],'all_cases':accounting(after['details'])},
        'signal_transitions':[r['id'] for r in rows if r['signal_changed']],
        'details':rows,'limitation':LIMITATION,
        'implementation_sha256':{name:hashlib.sha256((root/name).read_bytes()).hexdigest()
          for name in ('immune_local/code_structure.py','immune_local/code_structure_step02.py',
                       'immune_local/coverage_eval.py','immune_local/transfer_audit.py',
                       'immune_local/result_cache.py','immune_local/cli.py')},
        'environment':{'python':platform.python_version(),'system':platform.system()}}


def render_report(report):
    esc=lambda value:html.escape(str(value),quote=True)
    rows=[]
    for row in report['details']:
        old,new=row['before'],row['after']
        values=(row['id'],row['label'],'Sí' if old['signal'] else 'No',
                'Sí' if new['signal'] else 'No', 'Parcial' if new['partial'] else 'Sin límite declarado',
                ', '.join(new['analysis']['limitations']),row['note'])
        rows.append('<tr>'+''.join('<td>'+esc(v)+'</td>' for v in values)+'</tr>')
    before=report['before']['all_cases']; after=report['after']['all_cases']
    summary=(f"Casos de revisión con señal: {len(before['review']['with_signal'])}/{before['review']['total']} → "
             f"{len(after['review']['with_signal'])}/{after['review']['total']}. "
             f"Controles con señal: {len(before['control']['with_signal'])}/{before['control']['total']} → "
             f"{len(after['control']['with_signal'])}/{after['control']['total']}.")
    return '''<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>IMMUNE · Plan maestro · Paso 2</title><style>body{font:16px system-ui;max-width:1200px;margin:32px auto;padding:0 20px;background:#101925;color:#e8edf3}h1{color:#7bddd1}table{border-collapse:collapse;width:100%}td,th{padding:12px;border:1px solid #405066;text-align:left}pre{white-space:pre-wrap;overflow-wrap:anywhere}.scroll{overflow:auto}a{color:#7bddd1}</style>
<h1>IMMUNE · Plan maestro · Paso 2</h1><p>''' + esc(summary) + '''</p>
<p>Evaluación completada no significa protección aprobada. Se cambió el analizador determinista; no el SLM.</p><p>''' + esc(LIMITATION) + '''</p>
<div class="scroll"><table><thead><tr><th>Caso</th><th>Etiqueta</th><th>Señal antes</th><th>Señal después</th><th>Cobertura después</th><th>Límites</th><th>Auditoría</th></tr></thead><tbody>''' + ''.join(rows) + '''</tbody></table></div>
<p><a href="report.json">Evidencia JSON completa</a></p><details><summary>Todos los recuentos</summary><pre>''' + esc(json.dumps({'before':report['before'],'after':report['after']},ensure_ascii=False,indent=2)) + '</pre></details></html>'


def write_report(report, parent):
    parent=Path(parent);parent.mkdir(parents=True,exist_ok=True)
    folder=Path(tempfile.mkdtemp(prefix='coverage-master02-',dir=parent)).resolve()
    write_private(folder/'report.json',json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    write_private(folder/'report.html',render_report(report))
    return folder
