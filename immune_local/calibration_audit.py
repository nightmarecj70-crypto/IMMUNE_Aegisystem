"""Calibración emparejada y comprobable; las muestras son texto, nunca programas."""
import hashlib
import html
import json
from pathlib import Path
import tempfile
from .code_structure_step02 import analyze_structure as before_analyzer
from .code_structure_current import analyze_structure as after_analyzer, ANALYZER_VERSION
from .coverage_eval import evaluate
from .transfer_audit import DATASET_SHA256, accounting
from .clamav_validation import write_private

ROOT = Path(__file__).resolve().parents[1]
REFERENCE_SHA256 = '815bed4538b50c4c6a64078326007eaf5da59352c53fce21220cec46b3621907'
LIMITATION = ('Lote conocido y contrastes redactados por el proyecto, sin evaluación independiente. '
              'Una señal pide revisión y una ausencia de señales no demuestra seguridad. '
              'La cobertura parcial se conserva; no se ejecutan muestras ni el SLM.')

def compare(dataset):
    before=evaluate(dataset,analyzer=before_analyzer)
    after=evaluate(dataset,analyzer=after_analyzer)
    return {'dataset':dataset['dataset'],'case_count':len(dataset['cases']),
            'before':{'summary':before['summary'],'all_cases':accounting(before['details'])},
            'after':{'summary':after['summary'],'all_cases':accounting(after['details'])},
            'transitions':[old['id'] for old,new in zip(before['details'],after['details'])
                           if old['signal']!=new['signal']],
            'details':[{'id':old['id'],'label':old['label'],'before':old,'after':new}
                       for old,new in zip(before['details'],after['details'])]}

def build_report(root=ROOT):
    raw=(root/'examples/transfer_cases_v1.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=DATASET_SHA256:
        raise ValueError('El lote de referencia cambió; comparación cancelada.')
    if hashlib.sha256((root/'immune_local/code_structure_step02.py').read_bytes()).hexdigest()!=REFERENCE_SHA256:
        raise ValueError('El analizador de referencia del Paso 2 cambió.')
    contrast=(root/'examples/master03_contrasts.json').read_bytes()
    known=compare(json.loads(raw)); checks=compare(json.loads(contrast))
    old=known['before']['all_cases'];new=known['after']['all_cases']
    # Este criterio verifica regresión del lote, no eficacia de protección real.
    preserved=set(old['review']['with_signal']) <= set(new['review']['with_signal'])
    improved=len(new['control']['with_signal']) < len(old['control']['with_signal'])
    return {'stage':'master_step_03_project_calibration','evaluation_completed':True,
            'regression_check':'passed' if preserved and improved else 'failed',
            'analyzer_version':ANALYZER_VERSION,'groups':{'known':known,'contrasts':checks},
            'dataset_sha256':DATASET_SHA256,'contrast_sha256':hashlib.sha256(contrast).hexdigest(),
            'implementation_sha256':{name:hashlib.sha256((root/name).read_bytes()).hexdigest()
             for name in ('immune_local/code_structure_step02.py','immune_local/code_structure_current.py')},
            'samples_executed':False,'slm_run':False,'active_rules_changed':False,
            'analyzer_changed':True,'automatic_rule_promotion':False,
            'zero_day_confirmed':False,'protection_certified':False,
            'independent_validation':False,'limitation':LIMITATION}

def render_report(report):
    esc=lambda value:html.escape(str(value),quote=True)
    sections=[]
    for name,group in report['groups'].items():
        a=group['before']['all_cases'];b=group['after']['all_cases']
        heading=(f"{name}: revisión con señal {len(a['review']['with_signal'])}/{a['review']['total']} → "
                 f"{len(b['review']['with_signal'])}/{b['review']['total']}; controles con señal "
                 f"{len(a['control']['with_signal'])}/{a['control']['total']} → "
                 f"{len(b['control']['with_signal'])}/{b['control']['total']}")
        rows=[]
        for row in group['details']:
            old,new=row['before'],row['after']
            vals=(row['id'],row['label'],'Sí' if old['signal'] else 'No',
                  'Sí' if new['signal'] else 'No','Parcial' if new['partial'] else 'Sin límite declarado',
                  ', '.join(new['analysis']['limitations']))
            rows.append('<tr>'+''.join('<td>'+esc(v)+'</td>' for v in vals)+'</tr>')
        sections.append('<h2>'+esc(heading)+'</h2><div class="scroll"><table><thead><tr>'
            '<th>Caso</th><th>Etiqueta</th><th>Paso 2</th><th>Paso 3</th><th>Cobertura</th><th>Límites</th>'
            '</tr></thead><tbody>'+''.join(rows)+'</tbody></table></div>')
    return ('<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" '
            'content="width=device-width,initial-scale=1"><title>IMMUNE · Maestro 3</title>'
            '<style>body{font:16px system-ui;background:#101925;color:#e8edf3;max-width:1200px;'
            'margin:30px auto;padding:20px}h1{color:#7bddd1}table{border-collapse:collapse;width:100%}'
            'td,th{padding:10px;border:1px solid #405066;text-align:left}.scroll{overflow:auto}'
            'a{color:#7bddd1}</style><h1>IMMUNE · Plan maestro · Paso 3</h1><p>'+esc(LIMITATION)+
            '</p><p>K09: división literal reconocida. K10: rama False descartada. '
            'K03: continúa en revisión por shell=True. El analizador sí cambió; ninguna hipótesis '
            'del SLM se promovió a regla.</p>'+''.join(sections)+
            '<p><a href="report.json">Evidencia JSON completa</a></p></html>')

def write_report(report,parent):
    parent=Path(parent);parent.mkdir(parents=True,exist_ok=True)
    folder=Path(tempfile.mkdtemp(prefix='calibration-master03-',dir=parent)).resolve()
    write_private(folder/'report.json',json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    write_private(folder/'report.html',render_report(report))
    return folder
