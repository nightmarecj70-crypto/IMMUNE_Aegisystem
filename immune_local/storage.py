"""Estado privado, SQLite y memoria de confianza con caducidad."""
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import time
from urllib.parse import urlsplit

MAX_INPUT = 1024 * 1024

def host_key(url):
    value = urlsplit(url)
    if value.scheme not in ('https', 'http') or not value.hostname or value.username or value.password:
        raise ValueError('Usa una URL HTTP(S) sin usuario ni contraseña')
    # Aprobar un origen nunca aprueba subdominios ni cambia HTTP por HTTPS.
    host = value.hostname.encode('idna').decode('ascii').lower().rstrip('.')
    port = value.port or (443 if value.scheme == 'https' else 80)
    return f'{value.scheme}://{host}:{port}'

def digest(data):
    return hashlib.sha256(data).hexdigest()

def read_bounded(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as handle:
        info = os.fstat(handle.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_INPUT:
            raise ValueError('Se requiere archivo regular de hasta 1 MiB')
        data = handle.read(MAX_INPUT + 1)
        after = os.fstat(handle.fileno())
        if len(data) > MAX_INPUT or (info.st_size, info.st_mtime_ns, info.st_ctime_ns) != (after.st_size, after.st_mtime_ns, after.st_ctime_ns):
            raise ValueError('El archivo cambió durante la lectura o supera el límite')
        return data

class Store:
    def __init__(self, root):
        self.root = Path(root).absolute()
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        info = self.root.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError('El estado debe ser un directorio privado 0700 de este usuario, sin enlace')
        for name in ('inbox', 'quarantine'):
            child = self.root / name
            child.mkdir(mode=0o700, exist_ok=True)
            item = child.lstat()
            if not stat.S_ISDIR(item.st_mode) or item.st_uid != os.getuid() or item.st_mode & 0o077:
                raise ValueError('Subdirectorio de estado inseguro')
        self.path = self.root / 'immunesec.db'
        if self.path.exists() or self.path.is_symlink():
            info = self.path.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1:
                raise ValueError('La base no puede ser enlace ni archivo ajeno')
        self.db = sqlite3.connect(self.path, timeout=5)
        os.chmod(self.path, 0o600)
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.execute('PRAGMA synchronous=FULL')
        # Caché de páginas sugerida de 2 MiB por conexión, sin bajar la durabilidad.
        self.db.execute('PRAGMA cache_size=-2048')
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS trust(origin TEXT PRIMARY KEY, expires REAL, fingerprint TEXT);
        CREATE TABLE IF NOT EXISTS signatures(sha256 TEXT PRIMARY KEY, source TEXT);
        CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, at REAL, kind TEXT, data TEXT);
        CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY, at REAL, status TEXT, sha256 TEXT, text TEXT, result TEXT);
        CREATE TABLE IF NOT EXISTS hypotheses(id INTEGER PRIMARY KEY, job_id INTEGER, status TEXT, content TEXT);
        CREATE TABLE IF NOT EXISTS quarantine(id TEXT PRIMARY KEY, name TEXT, sha256 TEXT, status TEXT);
        ''')
        self.db.execute('CREATE INDEX IF NOT EXISTS jobs_sha_status ON jobs(sha256,status)')
        self.db.execute('CREATE INDEX IF NOT EXISTS jobs_status_id ON jobs(status,id)')
        self.db.commit()
    def close(self):
        self.db.close()
    def event(self, kind, data):
        # Mantener confirmación inmediata para las llamadas existentes.
        self.event_many([(kind, data)])

    def event_many(self, items):
        # Agrupar solo eventos ya disponibles; no acumularlos en RAM ni diferir auditoría.
        # Validación completa antes de escribir: un error no deja un lote a medias.
        if not isinstance(items, (list, tuple)) or not 1 <= len(items) <= 32:
            raise ValueError('El lote de auditoría debe contener entre 1 y 32 eventos.')
        rows = [(time.time(), kind, json.dumps(data)) for kind, data in items]
        with self.db:
            self.db.executemany('INSERT INTO events(at,kind,data) VALUES(?,?,?)', rows)
            # El umbral usa la clave primaria: conservar los 2000 IDs más recientes.
            self.db.execute('DELETE FROM events WHERE id < '
                            '(SELECT id FROM events ORDER BY id DESC LIMIT 1 OFFSET 1999)')

    def trust(self, url, hours=24, fingerprint=''):
        if not 0 < hours <= 168:
            raise ValueError('La confianza dura de 1 minuto a 168 horas')
        if fingerprint and not re.fullmatch('[0-9a-f]{64}', fingerprint):
            raise ValueError('Huella SHA-256 inválida')
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO trust VALUES(?,?,?)', (host_key(url), time.time()+hours*3600, fingerprint))
        self.event('trust_approved', {'origin':host_key(url), 'hours':hours})
    def trusted(self, url):
        row = self.db.execute('SELECT * FROM trust WHERE origin=? AND expires>?', (host_key(url), time.time())).fetchone()
        return dict(row) if row else None
    def signature(self, sha, source):
        if not re.fullmatch('[0-9a-f]{64}', sha) or not 1 <= len(source) <= 200:
            raise ValueError('Huella o procedencia inválida')
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO signatures VALUES(?,?)', (sha, source))
        self.event('signature_added', {'sha256':sha, 'source':source})
    def enqueue(self, data):
        sha = digest(data)
        self.db.execute('BEGIN IMMEDIATE')
        try:
            existing = self.db.execute("SELECT id FROM jobs WHERE sha256=? AND status IN ('queued','running')", (sha,)).fetchone()
            if existing:
                self.db.commit()
                return existing['id']
            if self.db.execute('SELECT count(*) FROM hypotheses').fetchone()[0] >= 200:
                raise ValueError('Hay 200 hipótesis; revisa y depura antes de seguir')
            if self.db.execute('SELECT count(*) FROM jobs').fetchone()[0] >= 100:
                raise ValueError('Cola/historial lleno (100); elimina trabajos terminados con prune')
            text = data[:12000].decode('utf-8', 'replace')
            cur = self.db.execute('INSERT INTO jobs(at,status,sha256,text) VALUES(?,?,?,?)', (time.time(),'queued',sha,text))
            self.db.commit()
            return cur.lastrowid
        except Exception:
            self.db.rollback()
            raise
    def claim(self):
        self.db.execute('BEGIN IMMEDIATE')
        row = self.db.execute("SELECT * FROM jobs WHERE status='queued' ORDER BY id LIMIT 1").fetchone()
        if row:
            self.db.execute("UPDATE jobs SET status='running' WHERE id=?", (row['id'],))
        self.db.commit()
        return dict(row) if row else None
    def finish(self, job, result):
        with self.db:
            self.db.execute('UPDATE jobs SET status=?,result=?,text=NULL WHERE id=?', (result['status'],json.dumps(result),job['id']))
            if result['status'] == 'candidate':
                self.db.execute('INSERT INTO hypotheses(job_id,status,content) VALUES(?,?,?)', (job['id'],'pending_review',json.dumps(result)))
        self.event('deep_result', {'job_id':job['id'], 'status':result['status']})
