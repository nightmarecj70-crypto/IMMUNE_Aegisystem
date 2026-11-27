"""Banco separado de etiquetas; compromisos locales no prueban independencia."""
import hashlib
import html
import json
import os
from pathlib import Path
import re
import secrets
from .storage import read_bounded
from .code_structure_current import analyze_structure

ROOT=Path(__file__).resolve().parents[1]
LIMITATION=('AST Python limitado, sin ejecución de muestras ni SLM/ClamAV. Las etiquetas son juicios '
 'del curador, no malware confirmado. Hashes y separación de archivos no autentican independencia '
 'ni impiden que el mismo usuario lea o modifique todo. No certifica protección ni zero-days.')

def digest(data):return hashlib.sha256(data).hexdigest()
def canonical(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
def exact(value,keys):
    if not isinstance(value,dict) or set(value)!=set(keys):raise ValueError('Campos no admitidos o incompletos.')
def load(path):
    # Lectura acotada de archivos regulares; nunca interpretar muestras como comandos.
    def unique(pairs):
        result={}
        for key,value in pairs:
            if key in result:raise ValueError('Clave JSON duplicada.')
            result[key]=value
        return result
    return json.loads(read_bounded(Path(path)).decode('utf-8'),object_pairs_hook=unique)
def save(path,value):
    raw=canonical(value)
    if len(raw)>1024*1024:raise ValueError('Informe demasiado grande.')
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as stream:stream.write(raw)
def identifier(value):
    if not isinstance(value,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,40}',value):raise ValueError('ID inválido.')
def provenance(value):
    exact(value,('source','author','independence_declared'))
    if type(value['independence_declared']) is not bool:raise ValueError('Declaración inválida.')
    for key in ('source','author'):
        if not isinstance(value[key],str) or not 1<=len(value[key])<=200:raise ValueError('Procedencia incompleta.')
def rows(value,keys):
    if not isinstance(value,list) or not 1<=len(value)<=100:raise ValueError('Se requieren 1–100 casos.')
    seen=set()
    for row in value:
        exact(row,keys);identifier(row['id'])
        if row['id'] in seen:raise ValueError('ID duplicado.')
        seen.add(row['id'])
def validate_public(public):
    exact(public,('schema','provenance','cases','answer_commitment'))
    if public['schema']!='immune-blind-v1':raise ValueError('Esquema inválido.')
    provenance(public['provenance']);rows(public['cases'],('id','text'))
    for row in public['cases']:
        if not isinstance(row['text'],str) or not 1<=len(row['text'].encode())<=8192:raise ValueError('Texto fuera de límites.')
    if not isinstance(public['answer_commitment'],str) or not re.fullmatch('[a-f0-9]{64}',public['answer_commitment']):raise ValueError('Compromiso inválido.')
    return public

def freeze():
    # Congelar todo el código Python del proyecto, no solo el nombre de versión.
    return {str(p.relative_to(ROOT)):digest(p.read_bytes()) for p in sorted(ROOT.rglob('*.py'))
      if not any(x in ('venv','.venv','reports','__pycache__') for x in p.relative_to(ROOT).parts)}

def prepare(curated):
    exact(curated,('provenance','cases'));provenance(curated['provenance'])
    rows(curated['cases'],('id','text','label','reason'))
    for row in curated['cases']:
        if row['label'] not in ('review','control','ambiguous'):raise ValueError('Etiqueta inválida.')
        if not isinstance(row['reason'],str) or not 1<=len(row['reason'])<=500:raise ValueError('Motivo obligatorio.')
    answers={'salt':secrets.token_hex(32),'cases':[{'id':r['id'],'label':r['label'],'reason':r['reason']} for r in curated['cases']]}
    public={'schema':'immune-blind-v1','provenance':curated['provenance'],
      'cases':[{'id':r['id'],'text':r['text']} for r in curated['cases']], 'answer_commitment':digest(canonical(answers))}
    validate_public(public)
    return public,answers

def predict(public,analyzer=analyze_structure):
    validate_public(public);before=freeze();details=[]
    for row in public['cases']:
        try:
            result=analyzer(row['text']);signal=bool(result['operations'])
            partial=bool(result['limitations']) or result['status']=='incomplete'
            details.append({'id':row['id'],'sample_sha256':digest(row['text'].encode()),'signal':signal,
                'partial':partial,'status':result['status'],'limitations':result['limitations']})
        except Exception as error:
            details.append({'id':row['id'],'sample_sha256':digest(row['text'].encode()),'signal':None,
                'partial':True,'status':'error','limitations':[type(error).__name__]})
    if freeze()!=before:raise ValueError('El código cambió durante la evaluación.')
    return {'schema':'immune-predictions-v1','public_sha256':digest(canonical(public)),
        'code_sha256':before,'details':details,'labels_loaded_by_predictor':False,
        'samples_executed':False,'slm_run':False,'active_rules_changed':False}

def score(public,answers,predictions):
    validate_public(public);exact(answers,('salt','cases'))
    if not isinstance(answers['salt'],str) or not re.fullmatch('[a-f0-9]{64}',answers['salt']):raise ValueError('Sal inválida.')
    rows(answers['cases'],('id','label','reason'))
    if digest(canonical(answers))!=public['answer_commitment']:raise ValueError('Etiquetas distintas del compromiso inicial.')
    exact(predictions,('schema','public_sha256','code_sha256','details','labels_loaded_by_predictor','samples_executed','slm_run','active_rules_changed'))
    if predictions['schema']!='immune-predictions-v1' or predictions['public_sha256']!=digest(canonical(public)):raise ValueError('Predicciones de otro lote.')
    if any(predictions[k] is not False for k in ('labels_loaded_by_predictor','samples_executed','slm_run','active_rules_changed')):raise ValueError('Indicadores incompatibles.')
    if predictions['code_sha256']!=freeze():raise ValueError('Código modificado desde las predicciones.')
    rows(predictions['details'],('id','sample_sha256','signal','partial','status','limitations'))
    labels={r['id']:r for r in answers['cases']};results={r['id']:r for r in predictions['details']}
    expected={r['id'] for r in public['cases']}
    if set(labels)!=expected or set(results)!=expected:raise ValueError('Faltan casos o hay casos adicionales.')
    counts={k:0 for k in ('tp','fp','tn','fn')};excluded=[];all_cases=[]
    for row in public['cases']:
        r=results[row['id']];label=labels[row['id']]['label']
        if label not in ('review','control','ambiguous'):raise ValueError('Etiqueta inválida.')
        if r['sample_sha256']!=digest(row['text'].encode()):raise ValueError('Huella de muestra distinta.')
        if type(r['partial']) is not bool or r['signal'] is not None and type(r['signal']) is not bool:raise ValueError('Predicción inválida.')
        if not isinstance(r['limitations'],list) or any(not isinstance(x,str) for x in r['limitations']):raise ValueError('Límites inválidos.')
        if r['status'] not in ('review','incomplete','no_supported_signal','error'):raise ValueError('Estado inválido.')
        if r['status']=='review' and r['signal'] is not True or r['status']=='no_supported_signal' and r['signal'] is not False:
            raise ValueError('Estado y señal incompatibles.')
        if (r['status']=='error')!=(r['signal'] is None):raise ValueError('Error y señal incompatibles.')
        if (r['limitations'] or r['status'] in ('incomplete','error')) and not r['partial']:raise ValueError('Cobertura parcial ocultada.')
        outcome='excluded'
        if label!='ambiguous' and not r['partial'] and r['signal'] is not None:
            outcome=('tp' if r['signal'] else 'fn') if label=='review' else ('fp' if r['signal'] else 'tn');counts[outcome]+=1
        else:excluded.append(row['id'])
        all_cases.append(dict(r,label=label,outcome=outcome,reason=labels[row['id']]['reason']))
    return {'stage':'master_step_27_separated_bench','status':'evaluation_completed', 'total':len(expected),
      'scored':sum(counts.values()),'counts_conclusive_only':counts,'excluded':excluded,'details':all_cases,
      'review_without_signal':[r['id'] for r in all_cases if r['label']=='review' and r['signal'] is False],
      'controls_with_signal':[r['id'] for r in all_cases if r['label']=='control' and r['signal'] is True],
      'public_sha256':predictions['public_sha256'],'prediction_sha256':digest(canonical(predictions)),
      'provenance':public['provenance'],'independence_verified':False,'blindness_verified':False,
      'samples_executed':False,'slm_run':False,'active_rules_changed':False,'protection_certified':False,'limitation':LIMITATION}

def report_html(report):
    return '<!doctype html><html lang="es"><meta charset="utf-8"><title>IMMUNE · Paso 27</title><h1>IMMUNE · Banco separado</h1><p>'+html.escape(LIMITATION)+'</p><pre style="white-space:pre-wrap">'+html.escape(json.dumps(report,ensure_ascii=False,indent=2))+'</pre></html>'
