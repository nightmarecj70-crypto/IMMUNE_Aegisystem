"""Paquete fuente firmado y acotado. Nunca ejecutar ni importar su contenido."""
import base64
import hashlib
import io
import json
from pathlib import Path,PurePosixPath
import re
import stat
import struct
import zipfile
from .update_crypto39 import UpdateError,public_id,public_from_private,sign,verify,read_file

MAX_ARCHIVE=16*1024**2
MAX_TOTAL=32*1024**2
MAX_FILE=2*1024**2
MAX_MANIFEST=512*1024
MAX_FILES=1000
DOMAIN=b'IMMUNE-LAB-UPDATE39\x00'

def sha(raw):return hashlib.sha256(raw).hexdigest()
def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()
def strict_json(raw):
    def pairs(items):
        result={}
        for key,value in items:
            if key in result:raise UpdateError('Clave JSON duplicada.')
            result[key]=value
        return result
    try:return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:(_ for _ in ()).throw(UpdateError('Número JSON no finito.')))
    except (UnicodeError,ValueError,RecursionError) as exc:raise UpdateError('JSON inválido o ambiguo.') from exc

def safe_name(name):
    if type(name) is not str or not 1<=len(name)<=200 or '\\' in name:
        raise UpdateError('Ruta de paquete inválida.')
    parts=name.split('/')
    if any(not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]*',p) or p in ('.','..') for p in parts):
        raise UpdateError('Ruta fuera del perfil fuente permitido.')
    if PurePosixPath(name).is_absolute() or name.lower().endswith(('.pem','.key','.der','.p12','.pfx')):
        raise UpdateError('Ruta absoluta o archivo de claves rechazado.')
    return name

def validate_manifest(manifest):
    required={'format','channel','sequence','version','schema','platform','key_id','files'}
    if type(manifest) is not dict or set(manifest)!=required:raise UpdateError('Metadatos incompletos.')
    if manifest['format']!='IMMUNE-UPDATE39-v1' or manifest['channel']!='laboratory' or manifest['platform']!='linux-python-source':
        raise UpdateError('Formato, canal o plataforma no admitidos.')
    if type(manifest['sequence']) is not int or not 1<=manifest['sequence']<=2**31-1:raise UpdateError('Secuencia inválida.')
    if type(manifest['schema']) is not int or not 1<=manifest['schema']<=100:raise UpdateError('Esquema inválido.')
    if type(manifest['version']) is not str or not re.fullmatch(r'lab-[0-9.]{1,30}',manifest['version']):raise UpdateError('Versión de laboratorio inválida.')
    if type(manifest['key_id']) is not str or not re.fullmatch('[a-f0-9]{64}',manifest['key_id']):raise UpdateError('Identificador de clave inválido.')
    files=manifest['files']
    if type(files) is not list or not 1<=len(files)<=MAX_FILES:raise UpdateError('Cantidad de archivos fuera de límites.')
    names=set();total=0
    for row in files:
        if type(row) is not dict or set(row)!={'path','size','sha256'}:raise UpdateError('Fila de archivos inválida.')
        name=safe_name(row['path'])
        if name.casefold() in names:raise UpdateError('Nombre duplicado o ambiguo por mayúsculas.')
        names.add(name.casefold())
        if type(row['size']) is not int or not 0<=row['size']<=MAX_FILE:raise UpdateError('Archivo excesivo.')
        if type(row['sha256']) is not str or not re.fullmatch('[a-f0-9]{64}',row['sha256']):raise UpdateError('Huella inválida.')
        total+=row['size']
    if total>MAX_TOTAL:raise UpdateError('Tamaño descomprimido excesivo.')
    for name in names:
        parts=name.split('/')
        if any('/'.join(parts[:index]) in names for index in range(1,len(parts))):raise UpdateError('Conflicto archivo/directorio.')
    if [r['path'] for r in files]!=sorted(r['path'] for r in files):raise UpdateError('Manifiesto no ordenado.')

def make_package(files, sequence, private_key, schema=1):
    der=public_from_private(private_key)
    for name,raw in files.items():
        safe_name(name)
        if type(raw) is not bytes or re.search(br'(?m)^-----BEGIN [A-Z ]*PRIVATE KEY-----',raw):
            raise UpdateError('Datos inválidos o clave privada detectada.')
    manifest={'format':'IMMUNE-UPDATE39-v1','channel':'laboratory','sequence':sequence,
        'version':'lab-39.'+str(sequence),'schema':schema,'platform':'linux-python-source','key_id':public_id(der),
        'files':[{'path':name,'size':len(raw),'sha256':sha(raw)} for name,raw in sorted(files.items())]}
    validate_manifest(manifest);meta=canonical(manifest)
    if len(meta)>MAX_MANIFEST:raise UpdateError('Manifiesto excesivo.')
    signature=sign(private_key,DOMAIN+meta)
    output=io.BytesIO()
    with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED,allowZip64=False) as archive:
        archive.writestr('manifest.json',meta);archive.writestr('signature.ed25519',signature)
        for name,raw in sorted(files.items()):archive.writestr('payload/'+name,raw)
    raw=output.getvalue()
    if len(raw)>MAX_ARCHIVE:raise UpdateError('Paquete excede16MiB.')
    return raw

def checked_zip(raw):
    # Rechazar ZIP64, comentarios y directorios centrales desmesurados antes de ZipFile.
    if type(raw) is not bytes or not 22<=len(raw)<=MAX_ARCHIVE or raw[-22:-18]!=b'PK\x05\x06':
        raise UpdateError('ZIP truncado, comentado o excesivo.')
    _,disk,central_disk,on_disk,count,size,offset,comment=struct.unpack('<4s4H2IH',raw[-22:])
    if disk or central_disk or comment or on_disk!=count or not 3<=count<=MAX_FILES+2 or size>256*1024 or offset+size!=len(raw)-22:
        raise UpdateError('Directorio central no admitido.')
    try:
        archive=zipfile.ZipFile(io.BytesIO(raw))
        infos=archive.infolist()
        if len(infos)!=count or len({i.filename for i in infos})!=count:raise UpdateError('Miembros ZIP duplicados o contador falso.')
        for info in infos:
            mode=info.external_attr>>16
            if info.extract_version>=45 or info.is_dir() or stat.S_IFMT(mode) not in (0,stat.S_IFREG) or info.flag_bits&1 or info.compress_type not in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED):
                raise UpdateError('ZIP contiene enlaces, directorios, cifrado o tipo no admitido.')
            if info.file_size>MAX_FILE:raise UpdateError('Miembro ZIP excesivo.')
        if sum(i.file_size for i in infos)>MAX_TOTAL+MAX_MANIFEST+64:raise UpdateError('ZIP descomprimido excesivo.')
        return archive
    except (zipfile.BadZipFile,ValueError,OverflowError) as exc:raise UpdateError('ZIP inválido.') from exc

def trusted_der(manifest, trust):
    ident=manifest['key_id']
    if ident in trust['revoked'] or ident not in trust['keys']:raise UpdateError('Clave desconocida o revocada.')
    try:der=base64.b64decode(trust['keys'][ident],validate=True)
    except (ValueError,TypeError) as exc:raise UpdateError('Confianza inválida.') from exc
    if public_id(der)!=ident:raise UpdateError('Huella pública incoherente.')
    return der

def verify_package(raw, trust):
    try:
        with checked_zip(raw) as archive:
            if archive.getinfo('manifest.json').file_size>MAX_MANIFEST:raise UpdateError('Manifiesto excesivo.')
            meta=archive.read('manifest.json');manifest=strict_json(meta);validate_manifest(manifest)
            if canonical(manifest)!=meta:raise UpdateError('JSON no canónico.')
            if archive.getinfo('signature.ed25519').file_size!=64:raise UpdateError('Firma de tamaño inválido.')
            verify(trusted_der(manifest,trust),DOMAIN+meta,archive.read('signature.ed25519'))
            expected={'manifest.json','signature.ed25519'}|{'payload/'+r['path'] for r in manifest['files']}
            if set(archive.namelist())!=expected:raise UpdateError('Archivos adicionales o ausentes.')
            files={}
            for row in manifest['files']:
                info=archive.getinfo('payload/'+row['path'])
                if info.file_size!=row['size']:raise UpdateError('Tamaño firmado distinto.')
                content=archive.read(info)
                if len(content)!=row['size'] or sha(content)!=row['sha256']:raise UpdateError('Contenido alterado.')
                files[row['path']]=content
        return manifest,files
    except (zipfile.BadZipFile,KeyError,RuntimeError,NotImplementedError) as exc:raise UpdateError('Paquete no verificable.') from exc
