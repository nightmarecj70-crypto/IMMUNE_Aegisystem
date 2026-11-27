"""Paso 16: análisis de bytes y retención reversible de copias; sin eliminación."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import uuid

from .clamav import ClamAVScanner, MAX_BYTES
from .filters import inspect
from .storage import Store, read_bounded

LIMITATION = ('Retención de una copia local, no bloqueo de procesos ni vigilancia en tiempo real. '
              'Una firma no demuestra infección; no_match no demuestra seguridad. '
              'Las heurísticas solicitan revisión y no añaden confianza. No elimina originales, '
              'no ejecuta muestras y no certifica resistencia a procesos del mismo usuario o root.')


def checked_directory(path):
    """Rechaza enlaces en todos los componentes y directorios finales compartidos."""
    path = Path(path).absolute()
    for item in [*reversed(path.parents), path]:
        if item.is_symlink():
            raise ValueError('No se admiten enlaces en el estado')
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError('Se requiere directorio privado 0700 de este usuario')
    return path


def write_new(path, data):
    """Creación exclusiva: nunca reemplaza archivos; confirma escritura en disco."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


class RetentionVault:
    """SQLite registra copias y huellas; restaurar crea otra copia sin ejecutar."""
    def __init__(self, root):
        root = Path(root).absolute()
        # Se comprueban padres antes de crear para no escribir a través de enlaces.
        for item in [*reversed(root.parents), root]:
            if item.is_symlink():
                raise ValueError('No se admiten enlaces en el estado')
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        checked_directory(root)
        self.store = Store(root)
        self.root = root
        for name in ('retained16', 'restored16'):
            path = root / name
            path.mkdir(mode=0o700, exist_ok=True)
            checked_directory(path)
        self.store.db.execute('''CREATE TABLE IF NOT EXISTS retention16(
            id TEXT PRIMARY KEY, sha256 TEXT, bytes INTEGER, signature TEXT, status TEXT)''')
        self.store.db.commit()

    def close(self):
        self.store.close()

    def retain(self, data, signature):
        if type(data) is not bytes or len(data) > MAX_BYTES:
            raise ValueError('Copia de hasta 1 MiB')
        if not valid_signature(signature):
            raise ValueError('Firma de coincidencia inválida')
        checked_directory(self.root / 'retained16')
        item = uuid.uuid4().hex
        sha = hashlib.sha256(data).hexdigest()
        # Serializar cuota e inserción evita excederla con dos auxiliares.
        # Registrar antes de escribir conserva evidencia de interrupciones.
        self.store.db.execute('BEGIN IMMEDIATE')
        try:
            count = self.store.db.execute('SELECT count(*) FROM retention16').fetchone()[0]
            if count >= 100:
                raise ValueError('Límite de 100 copias; no se borran automáticamente')
            self.store.db.execute('INSERT INTO retention16 VALUES(?,?,?,?,?)',
                                  (item, sha, len(data), signature, 'prepared'))
            self.store.db.commit()
        except Exception:
            self.store.db.rollback()
            raise
        write_new(self.root / 'retained16' / item, data)
        with self.store.db:
            self.store.db.execute("UPDATE retention16 SET status='snapshot_retained' WHERE id=?", (item,))
        self.store.event('signature_snapshot_retained', {'id':item, 'sha256':sha})
        return {'id':item, 'status':'snapshot_retained', 'sha256':sha,
                'original_removed':False, 'snapshot_executable':False}

    def inventory(self):
        return [dict(row) for row in self.store.db.execute('SELECT * FROM retention16 ORDER BY rowid')]

    def restore_copy(self, item):
        if type(item) is not str or not re.fullmatch('[0-9a-f]{32}', item):
            raise ValueError('ID inválido')
        row = self.store.db.execute('SELECT * FROM retention16 WHERE id=?', (item,)).fetchone()
        if row is None or row['status'] != 'snapshot_retained':
            raise ValueError('Copia no restaurable en este estado')
        checked_directory(self.root / 'retained16')
        checked_directory(self.root / 'restored16')
        source = self.root / 'retained16' / item
        info = source.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid != os.getuid() or info.st_mode & 0o177:
            raise ValueError('Copia retenida insegura')
        data = read_bounded(source)
        if len(data) != row['bytes'] or hashlib.sha256(data).hexdigest() != row['sha256']:
            raise ValueError('La copia cambió; restauración rechazada')
        target = self.root / 'restored16' / item
        write_new(target, data)
        with self.store.db:
            self.store.db.execute("UPDATE retention16 SET status='restored_copy' WHERE id=?", (item,))
        self.store.event('signature_snapshot_restored_copy', {'id':item, 'sha256':row['sha256']})
        return {'id':item, 'status':'restored_copy', 'path':str(target),
                'retained_copy_preserved':True, 'executed':False, 'safe':None}


def valid_signature(signature):
    return (type(signature) is str and
            re.fullmatch(r'[A-Za-z0-9_.:@+()/-]{1,240}', signature) is not None and
            not signature.startswith('Heuristics.'))


def evaluate(data, vault, *, scanner=None, kind='file'):
    """Un único conjunto de bytes alimenta ClamAV, filtros y copia retenida."""
    if type(data) is not bytes or len(data) > MAX_BYTES:
        raise ValueError('Se requieren bytes hasta 1 MiB')
    if kind not in ('file', 'code', 'html'):
        raise ValueError('Tipo no admitido')
    sha = hashlib.sha256(data).hexdigest()
    scan = (scanner or ClamAVScanner()).scan(data).to_dict()
    signals = inspect(data, kind, store=None)['signal_codes']
    result = {'stage':'master_step_16_av_retention', 'sha256':sha, 'scan':scan,
              'signal_codes':signals, 'decision':'retain_review', 'retention':None,
              'safe':None, 'samples_executed':False, 'original_removed':False,
              'trust_auto_added':False, 'active_rules_changed':False,
              'zero_day_confirmed':False, 'limitation':LIMITATION}
    # No confiar en un motor simulado con hash incompatible o versión ausente.
    identity = scan.get('sha256') == sha and str(scan.get('version', '')).startswith('ClamAV ')
    if not identity:
        result['reason'] = 'Huella o versión del resultado no verificable'
    elif scan.get('status') == 'matched' and valid_signature(scan.get('signature')):
        result['retention'] = vault.retain(data, scan['signature'])
        result['decision'] = 'signature_snapshot_retained'
    elif scan.get('status') == 'no_match' and not scan.get('signature') and not signals:
        result['decision'] = 'no_match_no_clearance'
    else:
        result['reason'] = 'Alerta heurística, señal estática, fallo o incertidumbre: conservar revisión'
    return result
