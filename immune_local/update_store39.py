"""Almacén de versiones de laboratorio: estado atómico y datos SQLite propios."""
import base64
from contextlib import contextmanager
import fcntl
import os
from pathlib import Path
import re
import shutil
import sqlite3
import stat
import tempfile
from .update_crypto39 import UpdateError,private_directory,read_file,write_new,public_id,public_from_private,sign,verify
from .signed_package39 import canonical,strict_json,sha,verify_package,MAX_ARCHIVE,MAX_FILE

TRUST_DOMAIN=b'IMMUNE-LAB-TRUST39\x00'

def sync_dir(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)

def atomic_json(path,value):
    path=Path(path)
    fd,temp=tempfile.mkstemp(prefix='atomic39-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as stream:
            stream.write(canonical(value));stream.flush();os.fsync(stream.fileno())
        os.replace(temp,path);sync_dir(path.parent)
    finally:
        if Path(temp).exists():Path(temp).unlink()

@contextmanager
def locked(root):
    root=private_directory(root)
    fd=os.open(root/'update.lock',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
    try:
        info=os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_nlink!=1 or info.st_mode&0o077:
            raise UpdateError('Lock inseguro.')
        try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError as exc:raise UpdateError('Otra actualización está activa.') from exc
        yield root
    finally:os.close(fd)

def load_trust(root):
    trust=strict_json(read_file(root/'trust.json',65536,True))
    if type(trust) is not dict or set(trust)!={'generation','keys','revoked'}:raise UpdateError('Confianza incompleta.')
    if type(trust['generation']) is not int or trust['generation']<1 or type(trust['keys']) is not dict or type(trust['revoked']) is not list:
        raise UpdateError('Confianza inválida.')
    if any(type(item) is not str for item in trust['revoked']):raise UpdateError('Revocaciones inválidas.')
    if not 1<=len(trust['keys'])<=16 or len(set(trust['revoked']))!=len(trust['revoked']) or not set(trust['revoked'])<=set(trust['keys']):
        raise UpdateError('Lista de confianza fuera de límites.')
    for ident,value in trust['keys'].items():
        try:der=base64.b64decode(value,validate=True)
        except (ValueError,TypeError) as exc:raise UpdateError('Clave pública inválida.') from exc
        if public_id(der)!=ident:raise UpdateError('Identificador público incoherente.')
    if not set(trust['keys'])-set(trust['revoked']):raise UpdateError('No queda ninguna clave activa.')
    return trust

def load_state(root):
    state=strict_json(read_file(root/'state.json',4096,True))
    if type(state) is not dict or set(state)!={'highest_sequence','current','previous','schema'} or type(state['highest_sequence']) is not int or state['highest_sequence']<0 or type(state['schema']) is not int or state['schema']!=1:
        raise UpdateError('Estado de actualización inválido.')
    for name in ('current','previous'):
        value=state[name]
        if value is not None and (type(value) is not str or not re.fullmatch('[a-f0-9]{64}',value)):
            raise UpdateError('Identificador de versión inválido.')
    if state['current'] is None and (state['previous'] is not None or state['highest_sequence']):raise UpdateError('Estado vacío incoherente.')
    return state

def data_schema(root):
    # Base creada por init_store: no abrir la base real de IMMUNE ni migrar datos del usuario.
    path=root/'lab_data.sqlite3';read_file(path,MAX_FILE,True)
    try:
        db=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=1)
        try:
            schema=db.execute('PRAGMA user_version').fetchone()[0]
            if db.execute('PRAGMA quick_check').fetchone()[0]!='ok':raise UpdateError('SQLite de laboratorio no íntegro.')
        finally:db.close()
    except sqlite3.Error as exc:raise UpdateError('No se pudo comprobar SQLite de laboratorio.') from exc
    return schema

def init_store(root,public_der):
    ident=public_id(public_der)
    with locked(root) as root:
        if set(p.name for p in root.iterdir())!={'update.lock'}:raise UpdateError('Inicialización solo en directorio nuevo/vacío.')
        releases=private_directory(root/'releases')
        db=sqlite3.connect(root/'lab_data.sqlite3')
        try:
            db.executescript("PRAGMA user_version=1; CREATE TABLE lab_data(value TEXT); INSERT INTO lab_data VALUES('IMMUNE39_BENIGN_DATA');")
            db.commit()
        finally:db.close()
        os.chmod(root/'lab_data.sqlite3',0o600)
        write_new(root/'trust.json',canonical({'generation':1,'keys':{ident:base64.b64encode(public_der).decode()},'revoked':[]}))
        write_new(root/'state.json',canonical({'highest_sequence':0,'current':None,'previous':None,'schema':1}))
        sync_dir(root)
    return {'status':'initialized_laboratory_store','key_id':ident,'public_key_authorship_verified':False}

def check_release(root,ident,trust):
    directory=private_directory(root/'releases'/ident)
    raw=read_file(directory/'bundle.zip',MAX_ARCHIVE,True)
    if sha(raw)!=ident:raise UpdateError('Paquete instalado alterado.')
    manifest,files=verify_package(raw,trust)
    expected={'bundle.zip'}|{'files/'+name for name in files}
    actual=set()
    for path in directory.rglob('*'):
        if path.is_symlink():raise UpdateError('Enlace en la versión instalada.')
        if path.is_file():actual.add(str(path.relative_to(directory)))
    if actual!=expected:raise UpdateError('Archivos instalados adicionales o ausentes.')
    for name,content in files.items():
        if read_file(directory/'files'/name,MAX_FILE,True)!=content:raise UpdateError('Archivo instalado alterado.')
    return manifest

def install(root,archive_path):
    # Una única copia en memoria se verifica y se extrae: sin releer una ruta intercambiable.
    raw=read_file(archive_path,MAX_ARCHIVE)
    with locked(root) as root:
        trust=load_trust(root);state=load_state(root)
        manifest,files=verify_package(raw,trust)
        if manifest['sequence']<=state['highest_sequence']:raise UpdateError('Paquete viejo o repetido: antirollback.')
        if manifest['schema']!=state['schema'] or data_schema(root)!=manifest['schema']:
            raise UpdateError('Esquema incompatible; no se migran datos.')
        releases=private_directory(root/'releases')
        current_size=sum(p.stat().st_size for p in releases.rglob('*') if p.is_file())
        if len(list(releases.iterdir()))>=8 or current_size+len(raw)+sum(map(len,files.values()))>128*1024**2:
            raise UpdateError('Presupuesto local de versiones agotado; no borrar evidencia automáticamente.')
        ident=sha(raw);destination=releases/ident
        if destination.exists():
            check_release(root,ident,trust)
        else:
            staging=Path(tempfile.mkdtemp(prefix='staging39-',dir=releases))
            try:
                write_new(staging/'bundle.zip',raw)
                for name,content in files.items():
                    target=staging/'files'/name;target.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
                    write_new(target,content)
                for path in sorted((p for p in staging.rglob('*') if p.is_dir()),key=lambda p:len(p.parts),reverse=True):sync_dir(path)
                sync_dir(staging);os.rename(staging,destination);sync_dir(releases)
            except BaseException:
                # Solo limpiar staging recién creado por esta llamada; versiones anteriores intactas.
                if staging.exists():shutil.rmtree(staging)
                raise
        check_release(root,ident,trust)
        atomic_json(root/'state.json',{'highest_sequence':manifest['sequence'],'current':ident,
                    'previous':state['current'],'schema':state['schema']})
        return {'status':'activated_laboratory_copy','sequence':manifest['sequence'],'release_id':ident,
                'installed_service_modified':False,'payload_executed':False,'commercial_release_ready':False}

def rollback(root):
    with locked(root) as root:
        trust=load_trust(root);state=load_state(root)
        if state['previous'] is None:raise UpdateError('No existe copia anterior para restaurar.')
        previous=check_release(root,state['previous'],trust)
        if previous['schema']!=state['schema'] or data_schema(root)!=state['schema']:
            raise UpdateError('Restauración incompatible con datos SQLite de laboratorio.')
        if previous['sequence']>state['highest_sequence']:raise UpdateError('Estado de versiones incoherente.')
        updated=dict(state,current=state['previous'],previous=state['current'])
        atomic_json(root/'state.json',updated)
        return {'status':'restored_previous_laboratory_copy','highest_sequence':updated['highest_sequence'],
                'restored_sequence':previous['sequence'],'sqlite_migrated':False,'payload_executed':False}

def rotation_packet(root,issuer_private,new_public,revoke=()):
    root=private_directory(root);trust=load_trust(root)
    issuer=public_id(public_from_private(issuer_private));new_id=public_id(new_public)
    payload={'format':'IMMUNE-TRUST39-v1','generation':trust['generation']+1,'previous_sha256':sha(canonical(trust)),
             'issuer':issuer,'new_key_id':new_id,'new_public':base64.b64encode(new_public).decode(),'revoke':list(revoke)}
    return canonical({'payload':payload,'signature':base64.b64encode(sign(issuer_private,TRUST_DOMAIN+canonical(payload))).decode()})

def apply_rotation(root,packet):
    if len(packet)>8192:raise UpdateError('Rotación excesiva.')
    envelope=strict_json(packet)
    if type(envelope) is not dict or set(envelope)!={'payload','signature'}:raise UpdateError('Rotación incompleta.')
    payload=envelope['payload']
    if type(payload) is not dict or set(payload)!={'format','generation','previous_sha256','issuer','new_key_id','new_public','revoke'}:
        raise UpdateError('Metadatos de rotación incompletos.')
    with locked(root) as root:
        trust=load_trust(root)
        if payload['format']!='IMMUNE-TRUST39-v1' or type(payload['generation']) is not int or payload['generation']!=trust['generation']+1 or payload['previous_sha256']!=sha(canonical(trust)):
            raise UpdateError('Rotación vieja o destinada a otra confianza.')
        issuer=payload['issuer']
        if type(issuer) is not str or issuer not in trust['keys'] or issuer in trust['revoked']:raise UpdateError('Emisor de rotación no autorizado.')
        try:
            signature=base64.b64decode(envelope['signature'],validate=True)
            issuer_der=base64.b64decode(trust['keys'][issuer],validate=True)
            new_der=base64.b64decode(payload['new_public'],validate=True)
        except (ValueError,TypeError) as exc:raise UpdateError('Datos criptográficos de rotación inválidos.') from exc
        verify(issuer_der,TRUST_DOMAIN+canonical(payload),signature)
        new_id=public_id(new_der)
        if new_id!=payload['new_key_id'] or new_id in trust['keys'] or len(trust['keys'])>=16:raise UpdateError('Nueva clave incoherente o ya conocida.')
        revoke=payload['revoke']
        if type(revoke) is not list or any(type(item) is not str for item in revoke) or len(set(revoke))!=len(revoke) or not set(revoke)<=set(trust['keys']):
            raise UpdateError('Revocaciones inválidas.')
        updated={'generation':payload['generation'],'keys':dict(trust['keys'],**{new_id:base64.b64encode(new_der).decode()}),
                 'revoked':sorted(set(trust['revoked'])|set(revoke))}
        atomic_json(root/'trust.json',updated)
        return {'status':'laboratory_trust_rotated','generation':updated['generation'],'new_key_id':new_id,
                'revoked':updated['revoked'],'authorship_independently_verified':False}

def status(root):
    with locked(root) as root:
        trust=load_trust(root);state=load_state(root)
        current=check_release(root,state['current'],trust) if state['current'] else None
        return {'state':state,'trust_generation':trust['generation'],'current_sequence':current['sequence'] if current else None,
                'data_schema':data_schema(root),'same_uid_tamper_resistant':False,'commercial_release_ready':False}
