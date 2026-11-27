"""Caché local de respuestas SLM verificadas en formato; no aprendizaje activo."""
import hashlib
import json
import math
import os
from pathlib import Path
import sqlite3
import stat
import time
from .local_setup import safe_directory
from .slm import analyze,load_config
from .slm_response import validate_response,unique_keys


def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True)


def file_digest(path,max_bytes=8*1024**3):
    path=Path(path).absolute()
    if any(p.is_symlink() for p in (path,*path.parents)):raise ValueError('Archivo con enlace no admitido.')
    descriptor=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(descriptor,'rb') as source:
        initial=os.fstat(source.fileno())
        if not stat.S_ISREG(initial.st_mode) or initial.st_size>max_bytes:raise ValueError('Archivo fuera de cobertura.')
        digest=hashlib.sha256();size=0
        for block in iter(lambda:source.read(1024*1024),b''):
            size+=len(block)
            if size>initial.st_size:raise ValueError('Archivo creció durante la huella.')
            digest.update(block)
        stamp=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
        if stamp(initial)!=stamp(os.fstat(source.fileno())) or stamp(initial)!=stamp(path.stat()):
            raise ValueError('Archivo cambió durante la huella.')
    return digest.hexdigest()


def cache_identity(text,config):
    if not isinstance(text,str) or len(text.encode('utf-8'))>config.get('max_input_bytes',12000):
        raise ValueError('Muestra supera el presupuesto; no se consulta caché ni modelo.')
    model_sha=file_digest(config['model'])
    if model_sha!=config['model_sha256']:raise ValueError('Huella actual del modelo distinta.')
    engine=Path(config['llama_cli'])
    if engine.name!='llama-completion' or not os.access(engine,os.X_OK):raise ValueError('Motor no ejecutable.')
    libraries=sorted(engine.parent.glob('*.so*'))
    if len(libraries)>32:raise ValueError('Demasiadas bibliotecas junto al motor.')
    library_hashes={p.name:file_digest(p.resolve(),1024**3) for p in libraries if p.is_file()}
    policy={name:file_digest(Path(__file__).parent/name,1024*1024) for name in
            ('slm.py','slm_response.py','runtime.py','hypothesis_cache.py')}
    identity={'sample_sha256':hashlib.sha256(text.encode('utf-8')).hexdigest(),
              'config':config,'engine_sha256':file_digest(engine,1024**3),
              'libraries':library_hashes,'policy':policy,'cache_version':1}
    return hashlib.sha256(canonical(identity).encode()).hexdigest()


def reusable(result,text,model_sha):
    if not isinstance(result,dict) or result.get('response_format_valid') is not True or result.get('model_sha256')!=model_sha:
        return False
    if result.get('active_rules_changed') is not False or result.get('zero_day_confirmed') is not False:
        return False
    try:
        response=validate_response(canonical(result['review']),text)
        expected={'review':'candidate','no_finding':'completed_no_finding','insufficient_context':'inconclusive'}[response['decision']]
        return result.get('status')==expected and result.get('validation')=='unverified_hypothesis'
    except (KeyError,ValueError,TypeError):return False


class HypothesisCache:
    def __init__(self,path,capacity=256,ttl_seconds=86400,clock=time.time):
        if type(capacity) is not int or not 1<=capacity<=256:raise ValueError('Capacidad: 1..256.')
        if type(ttl_seconds) is not int or not 1<=ttl_seconds<=86400:raise ValueError('Caducidad: 1..86400 segundos.')
        self.path=Path(path).absolute();self.capacity=capacity;self.ttl=ttl_seconds;self.clock=clock
        self.path.parent.mkdir(mode=0o700,parents=True,exist_ok=True);safe_directory(self.path.parent)
        if self.path.is_symlink():raise ValueError('Base con enlace no admitida.')
        try:
            descriptor=os.open(self.path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(descriptor)
        except FileExistsError:pass
        info=self.path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode&0o077:
            raise ValueError('Base debe ser privada y pertenecer al usuario.')
        if info.st_size>8*1024*1024:raise ValueError('Base supera 8 MiB.')
        self.db=sqlite3.connect(self.path,timeout=0.25)
        try:
            self.db.execute('PRAGMA journal_mode=DELETE')
            # Limitar páginas a unos 8 MiB; SQLite informa error si se llenan.
            page_size=self.db.execute('PRAGMA page_size').fetchone()[0]
            self.db.execute('PRAGMA max_page_count='+str((8*1024*1024)//page_size))
            self.db.execute('CREATE TABLE IF NOT EXISTS hypotheses '
                '(key TEXT PRIMARY KEY,created REAL NOT NULL,expires REAL NOT NULL,payload TEXT NOT NULL,digest TEXT NOT NULL)')
            self.db.commit()
        except Exception:
            self.db.close();raise
    def close(self):self.db.close()
    def get(self,key,text,model_sha):
        # SELECT no renueva caducidad ni escribe el contador de uso.
        row=self.db.execute('SELECT created,expires,CASE WHEN length(payload)<=16384 THEN payload ELSE NULL END,digest '
                            'FROM hypotheses WHERE key=?',(key,)).fetchone()
        if row is None:return None
        created,expires,payload,digest=row;now=self.clock()
        if any(type(value) not in (int,float) or not math.isfinite(value) for value in (created,expires,now)):
            return None
        if not created<=now<expires or expires-created>self.ttl or payload is None:return None
        if len(payload.encode())>16384 or hashlib.sha256(payload.encode()).hexdigest()!=digest:return None
        try:result=json.loads(payload,object_pairs_hook=unique_keys)
        except (ValueError,RecursionError):return None
        return result if reusable(result,text,model_sha) else None
    def put(self,key,result,text,model_sha):
        if not reusable(result,text,model_sha):return False
        # No guardar logs, tiempo de inferencia o la muestra completa; sí citas y explicación.
        compact={field:result[field] for field in ('status','model_sha256','review','validation',
                  'response_format_valid','active_rules_changed','zero_day_confirmed')}
        payload=canonical(compact)
        if len(payload.encode())>16384:return False
        now=self.clock()
        with self.db:
            self.db.execute('DELETE FROM hypotheses WHERE expires<=? OR created>?',(now,now))
            self.db.execute('INSERT OR REPLACE INTO hypotheses VALUES(?,?,?,?,?)',
                (key,now,now+self.ttl,payload,hashlib.sha256(payload.encode()).hexdigest()))
            excess=self.db.execute('SELECT count(*) FROM hypotheses').fetchone()[0]-self.capacity
            if excess>0:self.db.execute('DELETE FROM hypotheses WHERE key IN '
                '(SELECT key FROM hypotheses ORDER BY created,key LIMIT ?)',(excess,))
        return True
    def stats(self):
        return {'rows':self.db.execute('SELECT count(*) FROM hypotheses').fetchone()[0],
                'capacity':self.capacity,'ttl_seconds':self.ttl,'payload_limit_bytes':16384,
                'eviction':'expired_then_oldest_created','hits_write_to_db':False}


def cached_analyze(text,config_path,cache_path,ttl_seconds=86400):
    started=time.monotonic();cache=None
    try:
        config=load_config(config_path);key=cache_identity(text,config)
        cache=HypothesisCache(cache_path,ttl_seconds=ttl_seconds)
        saved=cache.get(key,text,config['model_sha256'])
        if saved is not None:
            return {**saved,'cache_status':'hit','engine_invoked':False,
                    'current_call_seconds':round(time.monotonic()-started,4),'cached_reasoning_verified':False}
        result=analyze(text,config_path)
        # Revalidar identidad tras la inferencia antes de guardar su resultado.
        stored=False
        if reusable(result,text,config['model_sha256']):
            if cache_identity(text,load_config(config_path))!=key:
                raise ValueError('Identidad cambió durante la inferencia; resultado no reutilizable.')
            stored=cache.put(key,result,text,config['model_sha256'])
        return {**result,'cache_status':'miss_stored' if stored else 'miss_not_stored',
                'connector_called':True,'current_call_seconds':round(time.monotonic()-started,4),
                'cached_reasoning_verified':False}
    except (OSError,ValueError,sqlite3.Error) as exc:
        return {'status':'error','reason':str(exc),'cache_status':'error','active_rules_changed':False,
                'zero_day_confirmed':False,'cached_reasoning_verified':False}
    finally:
        if cache is not None:cache.close()
