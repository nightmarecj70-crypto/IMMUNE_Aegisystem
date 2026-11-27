"""Caché acotada de metadatos; nunca convierte un resultado en permiso de ejecución."""
from collections import OrderedDict
import hashlib
import json
import math
from pathlib import Path
import re
import sqlite3
import time
from .code_structure_current import analyze_structure
from .filters import inspect
from .storage import digest, host_key

MAX_ROWS = 1000
MAX_RESULT_BYTES = 4096


def policy_key():
    # El cambio de implementación invalida las entradas anteriores sin migrarlas.
    root = Path(__file__).parent
    content = b'ast-metadata-v1\0' + (root/'code_structure.py').read_bytes()
    content += (root/'code_structure_current.py').read_bytes()
    content += (root/'result_cache.py').read_bytes() + (root/'filters.py').read_bytes()
    return hashlib.sha256(content).hexdigest()


def metadata(structure):
    """Guardar códigos/ubicaciones; no copiar expresiones ni documentos completos."""
    return {'status': structure['status'],
            'signal_codes': sorted({op['code'] for op in structure['operations']}),
            'locations': [{'line': op['line'], 'code': op['code']} for op in structure['operations']],
            'limitations': structure.get('limitations', []),
            'safe': None, 'zero_day_confirmed': False}


def valid_metadata(value):
    if not isinstance(value, dict) or set(value) != {'status','signal_codes','locations','limitations','safe','zero_day_confirmed'}:
        return False
    if value['status'] not in {'review','incomplete','no_supported_signal'} or value['safe'] is not None or value['zero_day_confirmed'] is not False:
        return False
    for name in ('signal_codes','limitations'):
        if not isinstance(value[name], list) or any(not isinstance(v,str) or len(v)>100 for v in value[name]):return False
    if not isinstance(value['locations'], list):return False
    for loc in value['locations']:
        if not isinstance(loc,dict) or set(loc)!={'line','code'} or type(loc['line']) is not int or loc['line']<1 or loc['code'] not in value['signal_codes']:return False
    if not {loc['code'] for loc in value['locations']}.issubset(value['signal_codes']):return False
    if value['status']=='review' and not value['signal_codes']:return False
    if value['status']=='no_supported_signal' and (value['signal_codes'] or value['limitations']):return False
    if value['status']=='incomplete' and not value['limitations']:return False
    return True


class ResultCache:
    def __init__(self, store, max_rows=MAX_ROWS, clock=time.time):
        if type(max_rows) is not int or not 1 <= max_rows <= MAX_ROWS:
            raise ValueError('Capacidad de caché inválida')
        self.max_rows = max_rows
        self.clock = clock
        self.pending_access = OrderedDict()
        self.access_sequence = 0
        self.recency_flush_failed = False
        self.closed = False
        # Conexión separada: no cambia el busy_timeout del núcleo existente.
        self.db = sqlite3.connect(store.path, timeout=0.002)
        self.db.row_factory = sqlite3.Row
        try:
            self.db.execute('PRAGMA cache_size=-1024')
            self.db.execute('''CREATE TABLE IF NOT EXISTS analysis_cache_v1(
                sha256 TEXT NOT NULL, policy TEXT NOT NULL, created REAL NOT NULL,
                expires REAL NOT NULL, payload TEXT NOT NULL,
                PRIMARY KEY(sha256,policy)) WITHOUT ROWID''')
            self.db.execute('CREATE INDEX IF NOT EXISTS analysis_cache_expiry ON analysis_cache_v1(expires)')
            # Migración aditiva: solo metadatos de caché, ninguna aprobación de confianza.
            columns = {row[1] for row in self.db.execute('PRAGMA table_info(analysis_cache_v1)')}
            if 'access_seq' not in columns:
                self.db.execute('ALTER TABLE analysis_cache_v1 ADD COLUMN access_seq INTEGER NOT NULL DEFAULT 0')
            self.db.execute('CREATE INDEX IF NOT EXISTS analysis_cache_access ON analysis_cache_v1(access_seq,created)')
            self.access_sequence = self.db.execute('SELECT COALESCE(MAX(access_seq),0) FROM analysis_cache_v1').fetchone()[0]
            self.db.commit()
        except Exception:
            self.db.close()
            raise

    def _touch(self, sha, policy, created):
        # Registrar recencia en RAM sin escribir en cada acierto.
        self.access_sequence += 1
        key = (sha, policy)
        self.pending_access.pop(key, None)
        self.pending_access[key] = (created, self.access_sequence)
        while len(self.pending_access) > MAX_ROWS:
            self.pending_access.popitem(last=False)

    def _flush_access(self):
        self.db.executemany('UPDATE analysis_cache_v1 SET access_seq=? '
                            'WHERE sha256=? AND policy=? AND created=?',
                            [(seq,sha,policy,created) for (sha,policy),(created,seq) in self.pending_access.items()])

    def close(self):
        if self.closed:return not self.recency_flush_failed
        try:
            with self.db:self._flush_access()
        except sqlite3.Error:
            # Notificar pérdida de recencia; el resultado nunca se convierte en confianza.
            self.recency_flush_failed = True
        finally:
            self.pending_access.clear()
            self.db.close()
            self.closed = True
        return not self.recency_flush_failed

    @staticmethod
    def validate_key(sha, policy):
        if not all(isinstance(v,str) and re.fullmatch('[0-9a-f]{64}', v) for v in (sha,policy)):
            raise ValueError('La clave debe contener dos hashes SHA-256')

    def get(self, sha, policy):
        self.validate_key(sha,policy)
        now = self.clock()
        try:
            row = self.db.execute('''SELECT payload,created FROM analysis_cache_v1
                WHERE sha256=? AND policy=? AND created<=? AND expires>?''', (sha,policy,now,now)).fetchone()
            if row is None:return None
            if len(row['payload'].encode()) > MAX_RESULT_BYTES:return None
            result=json.loads(row['payload'])
            if not valid_metadata(result):return None
            self._touch(sha, policy, row['created'])
            return result
        except (sqlite3.Error,ValueError,TypeError):
            # Caché corrupta/ocupada: recalcular. No declarar que el archivo es seguro.
            return None

    def put(self, sha, policy, result, ttl=3600):
        self.validate_key(sha,policy)
        if isinstance(ttl,bool) or not isinstance(ttl,(int,float)) or not math.isfinite(ttl) or not 1 <= ttl <= 86400:
            raise ValueError('TTL permitido: 1 a 86400 segundos')
        if not valid_metadata(result):raise ValueError('Metadatos inválidos')
        payload=json.dumps(result,separators=(',',':'))
        if len(payload.encode()) > MAX_RESULT_BYTES:return False
        now=self.clock()
        try:
            with self.db:
                self.db.execute('DELETE FROM analysis_cache_v1 WHERE expires<=? OR created>?',(now,now))
                self._flush_access()
                self.access_sequence = max(self.access_sequence,
                    self.db.execute('SELECT COALESCE(MAX(access_seq),0) FROM analysis_cache_v1').fetchone()[0]) + 1
                self.db.execute('INSERT OR REPLACE INTO analysis_cache_v1 '
                                '(sha256,policy,created,expires,payload,access_seq) VALUES(?,?,?,?,?,?)',
                                (sha,policy,now,now+ttl,payload,self.access_sequence))
                # Caducadas primero; después la menor secuencia de uso confirmado.
                excess=self.db.execute('SELECT count(*) FROM analysis_cache_v1').fetchone()[0]-self.max_rows
                if excess>0:
                    self.db.execute('''DELETE FROM analysis_cache_v1 WHERE (sha256,policy) IN
                        (SELECT sha256,policy FROM analysis_cache_v1 ORDER BY access_seq,created,sha256,policy LIMIT ?)''',(excess,))
            self.pending_access.clear()
            return True
        except sqlite3.Error:
            return False

    def stats(self):
        count=self.db.execute('SELECT count(*) FROM analysis_cache_v1').fetchone()[0]
        return {'rows':count,'capacity':self.max_rows,'max_payload_bytes':MAX_RESULT_BYTES,
                'eviction':'expired_then_buffered_lru','hits_write_to_db':False,
                'pending_access_rows':len(self.pending_access),
                'recency_persistence':'on_put_or_orderly_close',
                'cross_process_order_exact':False,
                'last_recency_flush_failed':self.recency_flush_failed}


def review_cached(store, cache, data, url='', analyzer=analyze_structure, kind='code'):
    if kind not in ('code','html','file'):raise ValueError('Tipo de snapshot inválido')
    if len(data)>12000:raise ValueError('La nueva caché admite snapshots de hasta 12000 bytes')
    if kind=='html' and not url:raise ValueError('HTML requiere URL de origen para resolver formularios')
    # Firmas y señales rápidas se revisan cada vez, incluso con confianza o acierto de caché.
    quick=inspect(data,'file',url,store)
    origin=host_key(url) if url else ''
    policy=digest((policy_key()+'\0'+kind+'\0'+origin).encode())
    sha=digest(data)
    result=cache.get(sha,policy) if cache else None
    hit=result is not None
    written=False
    if result is None:
        if kind=='code':
            result=metadata(analyzer(data.decode('utf-8','replace')))
        else:
            static=inspect(data,kind,url)
            codes=static['signal_codes']
            result={'status':'review' if codes else 'no_supported_signal',
                    'signal_codes':codes,'locations':[], 'limitations':[],
                    'safe':None,'zero_day_confirmed':False}
        if cache:written=cache.put(sha,policy,result)
    decision='review' if quick['signal_codes'] or result['signal_codes'] else 'incomplete' if result['limitations'] else 'unknown'
    if quick['decision']=='hash_match':decision='hash_match'
    if decision in ('review','incomplete','hash_match'):quick['repeat_prompt_suppressed']=False
    report={'decision':decision,'kind':kind,'sha256':sha,'quick':quick,'structure_metadata':result,
            'cache_hit':hit,'cache_written':written,'policy_sha256':policy,
            'sandbox':{'status':'not_run','eligibility':'manual_benign_lab_only',
                       'original_sample_will_not_execute':True},
            'trust_auto_added':False,'zero_day_confirmed':False,'active_rules_changed':False}
    store.event('cached_review',{'sha256':sha,'decision':decision,'cache_hit':hit})
    return report


def approve_snapshot(store, url, data, hours=1):
    # Aprobación humana exacta del origen Y contenido, no reputación universal del dominio.
    if not url.startswith('https://'):raise ValueError('La nueva aprobación requiere HTTPS')
    if isinstance(hours,bool) or not isinstance(hours,(int,float)) or not math.isfinite(hours) or not 1/60 <= hours <= 24:
        raise ValueError('La aprobación dura de un minuto a 24 horas')
    store.trust(url,hours,fingerprint=digest(data))
    return {'origin':host_key(url),'sha256':digest(data),'expires_hours':hours,
            'basis':'operator_approved_snapshot','passive_checks':'on_each_submitted_snapshot',
            'continuous_browser_monitoring':False,'safe':None}
