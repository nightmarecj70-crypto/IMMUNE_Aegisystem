"""Candidata congelada de laboratorio; no aprobar promesas sin validación."""
import hashlib,json
from pathlib import Path
from .package_audit import verify
from .storage import read_bounded

REQUIRED_GAPS={'independent_benchmark','real_browser_protection','operational_malware_containment',
 'production_service_self_defense','full_stack_long_run','arm_mobile_hardware','thermal_validation','redistribution_review'}

def source_snapshot(root):
    root=Path(root)
    return {str(p.relative_to(root)):hashlib.sha256(read_bounded(p)).hexdigest()
        for p in sorted(root.rglob('*.py'))
        if not any(x in ('venv','.venv','__pycache__','reports') or x.startswith('estado') for x in p.relative_to(root).parts)}

def validate_record(record):
    required={'schema','candidate_id','core_version','distribution','commercial_release_ready','evidence','blockers'}
    if not isinstance(record,dict) or set(record)!=required:raise ValueError('Registro de candidata incompleto.')
    if record['schema']!='immune-lab-rc-v1' or record['candidate_id']!='IMMUNE-Linux-lab-rc1':raise ValueError('Candidata distinta del esquema de laboratorio.')
    if record['core_version']!='0.8.0' or record['distribution']!='laboratory_candidate' or record['commercial_release_ready'] is not False:
        raise ValueError('Esta candidata no habilita una declaración comercial.')
    blockers=record['blockers']
    if not isinstance(blockers,list) or len(blockers)!=len(REQUIRED_GAPS):raise ValueError('Requisitos pendientes incompletos.')
    seen=set()
    for item in blockers:
        if not isinstance(item,dict) or set(item)!={'id','status','reason'}:raise ValueError('Requisito inválido.')
        if item['id'] not in REQUIRED_GAPS or item['id'] in seen:raise ValueError('Requisito desconocido o duplicado.')
        seen.add(item['id'])
        if item['status'] not in ('pending','partial') or not isinstance(item['reason'],str) or not 1<=len(item['reason'])<=1000:
            raise ValueError('No se puede aprobar un requisito sin nueva evidencia y revisión.')
    if not isinstance(record['evidence'],list) or not record['evidence']:raise ValueError('Falta evidencia de alcance.')
    return True

def audit(root):
    root=Path(root);integrity=verify(root)
    record=json.loads(read_bounded(root/'candidate_record.json'));validate_record(record)
    frozen=json.loads(read_bounded(root/'frozen_sources.json'))
    if not isinstance(frozen,dict) or not frozen or any(not isinstance(k,str) or not isinstance(v,str) for k,v in frozen.items()):raise ValueError('Inventario congelado inválido.')
    current=source_snapshot(root)
    differences=sorted(k for k in set(current)|set(frozen) if current.get(k)!=frozen.get(k))
    intact=integrity['status']=='verified_listed_files' and not differences
    return {'stage':'master_step_30_laboratory_candidate','candidate_id':record['candidate_id'],
      'status':'laboratory_candidate_verified_commercial_blocked' if intact else 'integrity_failed',
      'integrity':integrity,'frozen_python_files':len(frozen),'source_differences':differences,
      'commercial_release_ready':False,'blockers':record['blockers'],'evidence':record['evidence'],
      'evidence_independently_authenticated':False,'release_signed':False,'samples_executed':False,
      'system_modified':False,'limitation':'Congelación mediante huellas locales, no firma ni resistencia a manipulación del mismo usuario. Evidencia aportada por el operador, de alcance limitado. No certifica antivirus, zero-days, navegación protegida o cumplimiento comercial.'}
