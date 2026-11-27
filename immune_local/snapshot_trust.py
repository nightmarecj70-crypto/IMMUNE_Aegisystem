"""Memoria explícita de snapshots HTML: recurso, contenido, política y caducidad."""
import hashlib
import math
from pathlib import Path
import re
import time
from urllib.parse import urlsplit

from .filters import inspect
from .storage import host_key

MAX_BYTES = 16384
MAX_ROWS = 1000
LIMITATION = ('Aprobación del operador sobre HTML aportado, no reputación ni autenticación del sitio. '
              'Los filtros y firmas locales se comprueban en cada snapshot; tienen omisiones. '
              'Sin navegación ni monitor continuo, ClamAV o SLM en este flujo. '
              'El plazo usa el reloj del sistema: no garantiza caducidad frente a manipulación del reloj. '
              'Los registros locales no resisten a otro proceso del mismo usuario o root.')


def resource_key(url):
    """Guardar origen y hash del recurso, nunca parámetros de URL en texto claro."""
    if type(url) is not str or len(url.encode('utf-8')) > 512 or any(ord(c)<33 for c in url):
        raise ValueError('URL sin espacios/controles y de hasta 512 bytes')
    parsed=urlsplit(url)
    if parsed.scheme != 'https' or (parsed.port is not None and not 1<=parsed.port<=65535):
        raise ValueError('Aprobación limitada a HTTPS con puerto válido')
    origin=host_key(url)
    # Fragmentos no viajan al servidor; paths/queries diferentes quedan separados.
    resource=hashlib.sha256((origin+'\0'+(parsed.path or '/')+'\0'+parsed.query).encode()).hexdigest()
    return origin,resource


def policy_key():
    root=Path(__file__).parent
    data=b'trust18-html-v1\0'
    for name in ('snapshot_trust.py','filters.py'):
        data+=(root/name).read_bytes()+b'\0'
    return hashlib.sha256(data).hexdigest()


def validate_data(data):
    if type(data) is not bytes or len(data)>MAX_BYTES:
        raise ValueError('Se requieren bytes HTML hasta 16 KiB')
    data.decode('utf-8','strict')
    return hashlib.sha256(data).hexdigest()


class SnapshotTrust:
    """Tabla independiente; no convierte la confianza antigua por dominio en permiso."""
    def __init__(self,store,clock=time.time):
        self.store=store;self.clock=clock
        store.db.executescript('''CREATE TABLE IF NOT EXISTS snapshot_trust18(
            origin TEXT NOT NULL, resource TEXT NOT NULL, fingerprint TEXT NOT NULL,
            policy TEXT NOT NULL, created REAL NOT NULL, expires REAL NOT NULL,
            PRIMARY KEY(origin,resource)) WITHOUT ROWID;
            CREATE INDEX IF NOT EXISTS snapshot_trust18_expiry ON snapshot_trust18(expires);''')
        store.db.commit()

    def now(self):
        value=self.clock()
        if type(value) not in (int,float) or not math.isfinite(value) or value<0:
            raise ValueError('Reloj no válido: sin aprobación')
        return value

    def quick(self,data,url):
        # Firmas del Store sí se consultan; la tabla de confianza anterior no
        # debe decidir la supresión de avisos de este flujo nuevo.
        class SignatureView:
            db=self.store.db
            @staticmethod
            def trusted(url):return None
        return inspect(data,'html',url,SignatureView())

    def review(self,url,data):
        origin,resource=resource_key(url);sha=validate_data(data)
        now=self.now();policy=policy_key()
        quick=self.quick(data,url)
        row=self.store.db.execute('SELECT * FROM snapshot_trust18 WHERE origin=? AND resource=?',
                                  (origin,resource)).fetchone()
        status='not_approved'
        if row:
            valid = (all(type(row[k]) in (int,float) and math.isfinite(row[k]) for k in ('created','expires'))
                     and row['created']>=0 and 0<row['expires']-row['created']<=86400.001
                     and all(type(row[k]) is str and re.fullmatch('[0-9a-f]{64}',row[k]) for k in ('fingerprint','policy')))
            if not valid:status='record_invalid'
            elif now<row['created']:status='clock_before_approval'
            elif now>=row['expires']:status='expired'
            elif row['policy']!=policy:status='policy_changed'
            elif row['fingerprint']!=sha:status='content_changed'
            else:status='approval_match'
        if quick['signal_codes'] or quick['hash_source']:
            status='signals_detected'
        suppressed=status=='approval_match'
        return {'stage':'master_step_18_snapshot_review','origin':origin,'resource_sha256':resource,
                'sha256':sha,'policy_sha256':policy,'trust_status':status,
                'signal_codes':quick['signal_codes'],'hash_source':quick['hash_source'],
                'repeat_prompt_suppressed':suppressed,'filters_checked_this_call':True,
                'decision':'review' if status in ('signals_detected','content_changed','policy_changed','clock_before_approval','record_invalid') else 'unknown',
                'approval_remaining_seconds':round(max(0,row['expires']-now),3) if suppressed else 0,
                'safe':None,'trust_auto_added':False,'active_rules_changed':False,
                'site_authenticated':False,'continuous_monitoring':False,
                'zero_day_confirmed':False,'samples_executed':False,'limitation':LIMITATION}

    def approve(self,url,data,expected_sha256,*,acknowledged=False,ttl=3600):
        """Solo aprobación explícita de contenido exacto sin señales actuales."""
        if acknowledged is not True:raise ValueError('Requiere aprobación explícita del operador')
        if type(ttl) not in (int,float) or not math.isfinite(ttl) or not 1<=ttl<=86400:
            raise ValueError('TTL: de 1 a 86400 segundos')
        sha=validate_data(data)
        if type(expected_sha256) is not str or re.fullmatch('[0-9a-f]{64}',expected_sha256) is None or expected_sha256!=sha:
            raise ValueError('Huella no coincide: aprobación rechazada')
        report=self.review(url,data)
        if report['signal_codes'] or report['hash_source']:
            raise ValueError('Señales actuales: no se recuerda una aprobación en este flujo')
        now=self.now()
        self.store.db.execute('BEGIN IMMEDIATE')
        try:
            self.store.db.execute('DELETE FROM snapshot_trust18 WHERE expires<=? OR created>?',(now,now))
            exists=self.store.db.execute('SELECT 1 FROM snapshot_trust18 WHERE origin=? AND resource=?',
                                         (report['origin'],report['resource_sha256'])).fetchone()
            count=self.store.db.execute('SELECT count(*) FROM snapshot_trust18').fetchone()[0]
            if not exists and count>=MAX_ROWS:raise ValueError('Memoria llena: no se amplía ni aprueba automáticamente')
            self.store.db.execute('INSERT OR REPLACE INTO snapshot_trust18 VALUES(?,?,?,?,?,?)',
                                 (report['origin'],report['resource_sha256'],sha,report['policy_sha256'],now,now+ttl))
            self.store.db.commit()
        except Exception:
            self.store.db.rollback();raise
        self.store.event('snapshot18_operator_approved',{'origin':report['origin'],
                         'resource_sha256':report['resource_sha256'],'sha256':sha,'ttl':ttl})
        return {'status':'operator_approval_recorded','origin':report['origin'],
                'resource_sha256':report['resource_sha256'],'sha256':sha,'expires':now+ttl,
                'safe':None,'basis':'explicit_operator_snapshot_approval'}

    def revoke(self,url):
        origin,resource=resource_key(url)
        with self.store.db:
            cursor=self.store.db.execute('DELETE FROM snapshot_trust18 WHERE origin=? AND resource=?',(origin,resource))
        self.store.event('snapshot18_operator_revoked',{'origin':origin,'resource_sha256':resource})
        return {'status':'revoked' if cursor.rowcount else 'not_present','resource_sha256':resource}

    def stats(self):
        return {'rows':self.store.db.execute('SELECT count(*) FROM snapshot_trust18').fetchone()[0],
                'capacity':MAX_ROWS,'source_text_stored':False,'full_url_stored':False,
                'lookup_writes':False,'expiry_clock':'system_wall_clock'}
