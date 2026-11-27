"""Aprobación explícita de un snapshot ficticio local, nunca de todo un dominio."""
import hashlib,math,sqlite3,time
from pathlib import Path
ORIGIN='http://127.0.0.1:8765'
RESOURCE='/context'
SNAPSHOT=b'<h1>Guia ficticia IMMUNE</h1><p>Contenido benigno fijo del laboratorio.</p>'
POLICY=hashlib.sha256(b'IMMUNE34B-fixed-context-v1\0'+Path(__file__).read_bytes()).hexdigest()

def fingerprint(data):return hashlib.sha256(data).hexdigest()

class ContextMemory:
    def __init__(self,root,clock=time.time):
        from .storage import Store
        self.store=Store(root);self.db=self.store.db;self.clock=clock
        self.db.execute('PRAGMA busy_timeout=100')
        self.db.execute('CREATE TABLE IF NOT EXISTS context34b(origin TEXT,resource TEXT,sha TEXT,policy TEXT,created REAL,expires REAL,PRIMARY KEY(origin,resource)) WITHOUT ROWID');self.db.commit()
    def review(self,data=SNAPSHOT,origin=ORIGIN,resource=RESOURCE,policy=POLICY):
        now=self.clock();row=self.db.execute('SELECT sha,policy,created,expires FROM context34b WHERE origin=? AND resource=?',(origin,resource)).fetchone()
        valid=type(now) in (int,float) and math.isfinite(now) and row is not None and row[2]<=now<row[3] and row[3]-row[2]<=3600 and row[0]==fingerprint(data) and row[1]==policy
        return {'status':'approval_match' if valid else 'review_required','repeat_prompt_suppressed':bool(valid),'safe':None,'trust_auto_added':False,'scope':'exact_fixed_snapshot_only','origin':origin,'resource':resource,'sha256':fingerprint(data)}
    def approve(self,expected_sha,acknowledged=False,ttl=60):
        if acknowledged is not True or expected_sha!=fingerprint(SNAPSHOT):raise ValueError('Requiere aprobación explícita y huella exacta.')
        if type(ttl) is not int or not 1<=ttl<=3600:raise ValueError('TTL entero entre1 y3600.')
        now=self.clock()
        if type(now) not in (int,float) or not math.isfinite(now) or now<0:raise ValueError('Reloj inválido.')
        with self.db:self.db.execute('INSERT OR REPLACE INTO context34b VALUES(?,?,?,?,?,?)',(ORIGIN,RESOURCE,expected_sha,POLICY,now,now+ttl))
        return self.review()
    def revoke(self):
        with self.db:self.db.execute('DELETE FROM context34b')
        return self.review()
    def close(self):self.db.close()

def default_state():return Path.home()/'.local/state/immune-lab34b'
