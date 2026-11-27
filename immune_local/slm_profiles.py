"""Perfiles CPU y lectura acotada de metadatos GGUF, sin cargar tensores."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import struct

PROFILES={
    'cpu_small':{'threads':1,'memory_mb':2048,'timeout':180,'context_tokens':2048,
                 'max_tokens':256,'max_input_bytes':1024,'batch_tokens':128,'microbatch_tokens':32,'gpu_layers':0},
    'cpu_balanced':{'threads':2,'memory_mb':4096,'timeout':300,'context_tokens':4096,
                    'max_tokens':512,'max_input_bytes':4096,'batch_tokens':256,'microbatch_tokens':64,'gpu_layers':0}}
# Valores general.file_type declarados por el exportador; no validar todos los tensores.
QUANTIZED_TYPES={2,3,7,10,11,12,13,14,15,16,17,18}


class MetadataReader:
    def __init__(self,source):self.source=source;self.remaining=16*1024*1024
    def read(self,size):
        if not 0<=size<=self.remaining:raise ValueError('Metadatos exceden el límite de 16 MiB.')
        value=self.source.read(size);self.remaining-=size
        if len(value)!=size:raise ValueError('GGUF truncado.')
        return value
    def number(self,format):return struct.unpack('<'+format,self.read(struct.calcsize('<'+format)))[0]
    def string(self,capture=True):
        size=self.number('Q')
        if size>65536:raise ValueError('Cadena GGUF demasiado grande.')
        raw=self.read(size)
        return raw.decode('utf-8') if capture else None
    def value(self,kind,capture=False):
        formats={0:'B',1:'b',2:'H',3:'h',4:'I',5:'i',6:'f',7:'?',10:'Q',11:'q',12:'d'}
        if kind in formats:
            value=self.number(formats[kind]);return value if capture else None
        if kind==8:return self.string(capture)
        if kind==9:
            element=self.number('I');count=self.number('Q')
            if element==9 or count>200000:raise ValueError('Array GGUF fuera de cobertura.')
            for _ in range(count):self.value(element,False)
            return None
        raise ValueError('Tipo de metadato GGUF desconocido.')


def inspect_model(path):
    path=Path(path).absolute()
    if any(p.is_symlink() for p in (path,*path.parents)):raise ValueError('Modelo con enlace simbólico.')
    descriptor=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(descriptor,'rb') as source:
        initial=os.fstat(source.fileno())
        if not stat.S_ISREG(initial.st_mode) or not 24<=initial.st_size<=8*1024**3:
            raise ValueError('Modelo debe ser regular, de 24 bytes a 8 GiB.')
        reader=MetadataReader(source)
        if reader.read(4)!=b'GGUF':raise ValueError('No es GGUF.')
        version=reader.number('I');tensors=reader.number('Q');items=reader.number('Q')
        if version not in (2,3) or not 1<=tensors<=100000 or items>4096:
            raise ValueError('Cabecera GGUF fuera de cobertura.')
        selected={};seen=set()
        for _ in range(items):
            key=reader.string();kind=reader.number('I')
            if key in seen:raise ValueError('Clave GGUF duplicada.')
            seen.add(key)
            wanted=key in ('general.architecture','general.file_type','general.quantization_version')
            value=reader.value(kind,wanted)
            if wanted:selected[key]=value
        # Hash en bloques: no conservar los pesos en memoria. No autentica al publicador.
        source.seek(0);digest=hashlib.sha256()
        hashed=0
        for block in iter(lambda:source.read(1024*1024),b''):
            hashed+=len(block)
            if hashed>initial.st_size:raise ValueError('Modelo creció durante el hash.')
            digest.update(block)
        final=os.fstat(source.fileno());current=path.stat()
        stamp=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
        if stamp(initial)!=stamp(final) or stamp(initial)!=stamp(current):
            raise ValueError('Modelo cambió durante la inspección.')
    return {'gguf_version':version,'tensor_count_reported':tensors,'metadata':selected,
            'model_bytes':initial.st_size,'sha256':digest.hexdigest(),
            'tensor_payload_validated':False,'publisher_authenticated':False}


def configure_profile(engine,model,output,expected_sha,profile='cpu_small'):
    if profile not in PROFILES:raise ValueError('Perfil desconocido.')
    if not isinstance(expected_sha,str) or not re.fullmatch('[0-9a-f]{64}',expected_sha):
        raise ValueError('SHA-256 esperado: 64 caracteres hexadecimales minúsculos.')
    engine=Path(engine)
    if not engine.is_absolute() or any(p.is_symlink() for p in (engine,*engine.parents)) or not engine.is_file():
        raise ValueError('Ejecutable absoluto regular sin enlaces requerido.')
    if engine.name!='llama-completion' or not os.access(engine,os.X_OK):
        raise ValueError('Falta llama-completion ejecutable.')
    inspection=inspect_model(model)
    if inspection['sha256']!=expected_sha:raise ValueError('La huella esperada no coincide.')
    metadata=inspection['metadata']
    if metadata.get('general.architecture')!='qwen2':
        raise ValueError('Esta plantilla solo admite arquitectura qwen2; no cualquier GGUF.')
    file_type=metadata.get('general.file_type')
    if type(file_type) is not int or file_type not in QUANTIZED_TYPES:
        raise ValueError('Cuantización declarada fuera de cobertura.')
    config={'llama_cli':str(engine),'model':str(Path(model).absolute()),'model_sha256':expected_sha,**PROFILES[profile]}
    if inspection['model_bytes']>=config['memory_mb']*1024*1024:
        raise ValueError('El modelo supera el límite virtual del perfil; elegir un modelo menor.')
    output=Path(output).absolute()
    if any(p.is_symlink() for p in (output,*output.parents)):raise ValueError('Destino con enlaces no admitido.')
    descriptor=os.open(output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(descriptor,'w') as target:json.dump(config,target,indent=2)
    return {'profile':profile,'config':config,'inspection':inspection,'inference_run':False,
            'fits_in_memory_guaranteed':False,'quality_validated':False}
