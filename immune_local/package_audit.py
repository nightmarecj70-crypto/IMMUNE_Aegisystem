"""Verificación de integridad local; no certificación ni firma de autoría."""
import hashlib
import json
from pathlib import Path,PurePosixPath
import re
import stat
from .storage import read_bounded

def verify(root):
    root=Path(root)
    if root.is_symlink() or not root.is_dir():raise ValueError('Raíz debe ser un directorio sin enlace.')
    rows=read_bounded(root/'MANIFEST.sha256').decode('utf-8').splitlines()
    if not 1<=len(rows)<=2000:raise ValueError('Manifiesto vacío o excesivo.')
    seen=set();errors=[]
    for row in rows:
        if not re.fullmatch(r'[a-f0-9]{64}  [^\r\n]+',row):raise ValueError('Fila de manifiesto inválida.')
        expected,name=row.split('  ',1);path=PurePosixPath(name)
        if path.is_absolute() or '\\' in name or any(x in ('.','..','') for x in name.split('/')):raise ValueError('Ruta inválida.')
        if name in seen:raise ValueError('Ruta duplicada.')
        seen.add(name);target=root
        for part in path.parts:
            target=target/part
            if target.is_symlink():raise ValueError('Enlace rechazado: '+name)
        try:
            if not stat.S_ISREG(target.stat().st_mode):raise ValueError('Archivo irregular: '+name)
            data=read_bounded(target)
            if hashlib.sha256(data).hexdigest()!=expected:errors.append({'path':name,'reason':'hash_mismatch'})
        except FileNotFoundError:errors.append({'path':name,'reason':'missing'})
    return {'stage':'master_step_28_package_integrity','status':'verified_listed_files' if not errors else 'failed',
      'listed_files':len(seen),'errors':errors,'unlisted_files_checked':False,'authorship_authenticated':False,
      'protection_certified':False,'commercial_release_ready':False,
      'limitation':'Comprueba archivos listados contra huellas locales. Un manifiesto alterado puede ocultar cambios. No autentica autoría, dependencias instaladas, archivos adicionales ni protección.'}

def check_record(record):
    required={'stage','distribution','core_version','commercial_release_ready','independent_bench_completed','full_stack_48h_validated','evidence','pending'}
    if not isinstance(record,dict) or set(record)!=required:raise ValueError('Registro de entrega incompleto.')
    if record['stage']!='master_step_28_documented_prototype' or record['distribution']!='laboratory_prototype':raise ValueError('Etapa o distribución inválida.')
    if any(record[k] is not False for k in ('commercial_release_ready','independent_bench_completed','full_stack_48h_validated')):raise ValueError('No hay evidencia para habilitar estas afirmaciones.')
    if not isinstance(record['evidence'],list) or not record['evidence'] or not isinstance(record['pending'],list) or not record['pending']:raise ValueError('Evidencia y pendientes obligatorios.')
    return {'status':'record_consistent','claims_verified':False}
