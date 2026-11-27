"""Congelación y auditoría local de candidata; nunca inferir aprobación comercial."""
import base64
import json
import os
from pathlib import Path
from . import signed_package39 as package
from . import update_crypto39 as crypto
from .release_audit import REQUIRED_GAPS

DOMAIN=b'IMMUNE-LAB-CANDIDATE40\x00'
IGNORED_DIRS={'reports','venv','.venv','__pycache__','.git','.pytest_cache','node_modules','build','dist','dist39','dist40'}
IGNORED_FILES={'MANIFEST.sha256','.gitignore','.gitattributes','.editorconfig','.DS_Store'}
ARTIFACTS={'candidate.json','candidate.sig','public.der','source.zip'}
CANDIDATE_ID='IMMUNE-Linux-lab-rc3-step40-r1'
SEQUENCE=41

def current_sources(root):
    """Inventario acotado; detectar archivos extra fuera de las exclusiones declaradas."""
    root=Path(root).absolute()
    if any(p.is_symlink() for p in (root,*root.parents)) or not root.is_dir():
        raise crypto.UpdateError('Raíz ausente o con enlaces.')
    result={};total=0
    for directory,dirs,files in os.walk(root,followlinks=False):
        dirs[:]=sorted(d for d in dirs if d not in IGNORED_DIRS)
        for name in dirs:
            if (Path(directory)/name).is_symlink():raise crypto.UpdateError('Directorio fuente enlazado.')
        for name in sorted(files):
            if name in IGNORED_FILES or name.endswith('.local.json'):continue
            path=Path(directory)/name;relative=str(path.relative_to(root));package.safe_name(relative)
            raw=crypto.read_file(path,package.MAX_FILE);total+=len(raw);result[relative]=raw
            if len(result)>package.MAX_FILES or total>package.MAX_TOTAL:
                raise crypto.UpdateError('Inventario fuente fuera del presupuesto.')
    if not result:raise crypto.UpdateError('Inventario fuente vacío.')
    return result

def validate_record(record):
    fields={'schema','candidate_id','core_version','distribution','sequence','commercial_release_ready',
            'source_archive_sha256','public_key_id','source_files','evidence_summary_path','blockers'}
    if type(record) is not dict or set(record)!=fields:raise crypto.UpdateError('Registro40 incompleto.')
    if record['schema']!='immune-lab-candidate40-v1' or record['candidate_id']!=CANDIDATE_ID or record['core_version']!='0.8.0' or record['distribution']!='laboratory_candidate':
        raise crypto.UpdateError('Identidad/alcance de candidata incorrectos.')
    if record['commercial_release_ready'] is not False or type(record['sequence']) is not int or record['sequence']!=SEQUENCE:
        raise crypto.UpdateError('Esta candidata no habilita lanzamiento comercial.')
    if type(record['source_files']) is not int or not 1<=record['source_files']<=package.MAX_FILES:
        raise crypto.UpdateError('Recuento de fuentes inválido.')
    for name in ('source_archive_sha256','public_key_id'):
        import re
        if type(record[name]) is not str or not re.fullmatch('[a-f0-9]{64}',record[name]):raise crypto.UpdateError('Huella inválida.')
    if record['evidence_summary_path']!='docs/step40/operator_evidence.json':raise crypto.UpdateError('Referencia de evidencia desconocida.')
    rows=record['blockers']
    if type(rows) is not list or len(rows)!=8:raise crypto.UpdateError('Deben figurar las ocho brechas.')
    seen=set()
    for row in rows:
        if type(row) is not dict or set(row)!={'id','status','reason'}:raise crypto.UpdateError('Brecha incompleta.')
        if type(row['id']) is not str or row['id'] not in REQUIRED_GAPS or row['id'] in seen:raise crypto.UpdateError('Brecha desconocida o repetida.')
        if row['status'] not in ('partial','pending') or type(row['reason']) is not str or not 1<=len(row['reason'])<=1600:
            raise crypto.UpdateError('No hay evidencia para aprobar brechas comerciales.')
        seen.add(row['id'])
    return record

def build_candidate(root,private_key,blockers):
    root=Path(root).absolute();files=current_sources(root)
    der=crypto.public_from_private(private_key);ident=crypto.public_id(der)
    raw=package.make_package(files,SEQUENCE,private_key)
    record={'schema':'immune-lab-candidate40-v1','candidate_id':CANDIDATE_ID,'core_version':'0.8.0',
        'distribution':'laboratory_candidate','sequence':SEQUENCE,'commercial_release_ready':False,
        'source_archive_sha256':package.sha(raw),'public_key_id':ident,'source_files':len(files),
        'evidence_summary_path':'docs/step40/operator_evidence.json','blockers':blockers}
    validate_record(record)
    if record['evidence_summary_path'] not in files:raise crypto.UpdateError('Falta resumen de evidencia.')
    folder=root/'dist40'
    if folder.exists():raise crypto.UpdateError('No sobrescribir congelación existente.')
    folder.mkdir(mode=0o700)
    crypto.write_new(folder/'source.zip',raw);crypto.write_new(folder/'public.der',der)
    metadata=package.canonical(record);crypto.write_new(folder/'candidate.json',metadata)
    crypto.write_new(folder/'candidate.sig',crypto.sign(private_key,DOMAIN+metadata))
    return record

def review_long_receipt(receipt,current,config_bytes=None):
    # Validar campos de una declaración local; no autentica trazas, autoría ni carga continua.
    if type(receipt) is not dict:return {'status':'invalid_receipt','full_stack_validated':False}
    python_hashes={name:package.sha(raw) for name,raw in current.items() if name.endswith('.py')}
    duration=receipt.get('elapsed_monotonic_seconds');cycles=receipt.get('cycles_completed')
    checks={
        'stage':receipt.get('stage')=='master_step_36d_scheduled_stack',
        'completed_status':receipt.get('status')=='completed_48h_scheduled_scope',
        'duration':type(duration) in (int,float) and 172800<=duration<=7*86400,
        'cycles':type(cycles) is int and cycles>=2,
        'completion_flag':receipt.get('forty_eight_hours_completed') is True,
        'errors':receipt.get('errors')==[],
        'gaps':type(receipt.get('observation_gaps')) is int and receipt['observation_gaps']==0,
        'source_hashes':receipt.get('source_sha256')==python_hashes,
        'config_hash':config_bytes is not None and receipt.get('config_sha256')==package.sha(config_bytes),
    }
    return {'status':'local_periodic_receipt_fields_consistent' if all(checks.values()) else 'receipt_not_accepted',
            'checks':checks,'independently_authenticated':False,'full_stack_validated':False,
            'limitation':'Recibo local y huellas, no revisión de todos los ciclos ni estabilidad de toda la pila. No cambia las ocho brechas.'}

def audit(root,long_report=None,config=None):
    root=Path(root).absolute();folder=root/'dist40'
    if folder.is_symlink() or not folder.is_dir():raise crypto.UpdateError('Falta congelación40.')
    if set(p.name for p in folder.iterdir())!=ARTIFACTS:raise crypto.UpdateError('Artefactos de candidata adicionales o ausentes.')
    der=crypto.read_file(folder/'public.der',128);ident=crypto.public_id(der)
    meta=crypto.read_file(folder/'candidate.json',16384);record=package.strict_json(meta);validate_record(record)
    if package.canonical(record)!=meta or record['public_key_id']!=ident:raise crypto.UpdateError('Registro no canónico o clave distinta.')
    crypto.verify(der,DOMAIN+meta,crypto.read_file(folder/'candidate.sig',64))
    raw=crypto.read_file(folder/'source.zip',package.MAX_ARCHIVE)
    if package.sha(raw)!=record['source_archive_sha256']:raise crypto.UpdateError('Paquete fuente alterado.')
    trust={'keys':{ident:base64.b64encode(der).decode()},'revoked':[]}
    manifest,frozen=package.verify_package(raw,trust)
    if manifest['sequence']!=SEQUENCE or len(frozen)!=record['source_files']:raise crypto.UpdateError('Paquete fuente fuera de candidata.')
    current=current_sources(root)
    differences=sorted(name for name in set(current)|set(frozen) if current.get(name)!=frozen.get(name))
    # El resumen firmado sigue siendo una síntesis del operador, no un informe independiente.
    if record['evidence_summary_path'] not in frozen:raise crypto.UpdateError('Falta evidencia en paquete firmado.')
    evidence=package.strict_json(frozen[record['evidence_summary_path']])
    if type(evidence) is not dict or evidence.get('source')!='operator_messages_summary' or evidence.get('independently_authenticated') is not False:
        raise crypto.UpdateError('Proveniencia de la evidencia no declarada correctamente.')
    status='candidate_integrity_verified_commercial_blocked' if not differences else 'candidate_integrity_failed'
    report={'stage':'master_step_40_candidate_audit','candidate_id':record['candidate_id'],'core_version':record['core_version'],
        'status':status,'source_files_checked':len(current),'source_differences':differences,
        'source_signature_verified':True,'candidate_record_signature_verified':True,
        'public_key_id':ident,'publisher_independently_authenticated':False,
        'extra_source_files_checked':True,'runtime_exclusions':sorted(IGNORED_DIRS),
        'commercial_release_ready':False,'external_audit_completed':False,
        'blockers':record['blockers'],'evidence_summary':evidence,'long_run_review':{'status':'not_supplied'},
        'slm_run':False,'clamav_run':False,'samples_executed':False,'installed_services_modified':False,
        'limitation':'Auditoría local de integridad y alcance, no auditoría externa de seguridad ni aprobación comercial. '
        'Clave pública incluida de laboratorio: mismo UID/root puede sustituir código, clave y metadatos. '
        'Venv, reportes, artefactos históricos y configuraciones.local quedan fuera de la congelación; '
        'dependencias instaladas, sistema, modelos y sensores no se autentican.'}
    if long_report is not None:
        receipt=package.strict_json(crypto.read_file(long_report,1024**2))
        config_bytes=crypto.read_file(config,65536) if config is not None else None
        report['long_run_review']=review_long_receipt(receipt,current,config_bytes)
    return report
