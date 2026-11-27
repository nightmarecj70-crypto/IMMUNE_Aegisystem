"""Puerta de flujo propia: retener antes de llamar al ejecutor autorizado."""
import hashlib, uuid
from pathlib import Path
from .av_retention import checked_directory
from .storage import Store

MAX_BYTES = 65536

def digest(data):
    return hashlib.sha256(data).hexdigest()

class ActiveFlow:
    """Estados durables; el ejecutor recibe los mismos bytes revisados, no una ruta."""
    def __init__(self, root):
        # Directorio privado nuevo; no mover, borrar ni cambiar el original.
        root = Path(root).absolute()
        for part in [*reversed(root.parents), root]:
            if part.is_symlink():raise ValueError('Estado sin enlaces.')
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        checked_directory(root)
        self.store = Store(root)
        self.db = self.store.db
        self.db.execute("CREATE TABLE IF NOT EXISTS flow31(id TEXT PRIMARY KEY, sha TEXT NOT NULL, payload BLOB NOT NULL, state TEXT NOT NULL, assessment TEXT NOT NULL)")
        self.db.commit()

    def close(self):
        self.store.close()

    def submit(self, data, scanner):
        if type(data) is not bytes or not 0 < len(data) <= MAX_BYTES:
            raise ValueError('Entrada de 1 a 65536 bytes.')
        # El analizador es una dependencia confiable. Error o ausencia de coincidencias
        # nunca autoriza la ejecución. No se usa stdout de una muestra como decisión.
        try:
            result = scanner(data)
            assessment = result if result in ('matched', 'no_match', 'review') else 'unavailable'
        except Exception:
            assessment = 'unavailable'
        item = uuid.uuid4().hex
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            if self.db.execute('SELECT count(*) FROM flow31').fetchone()[0] >= 100:
                raise ValueError('Cuota de 100 solicitudes; no hay borrado automático.')
            self.db.execute('INSERT INTO flow31 VALUES(?,?,?,?,?)', (item,digest(data),data,'held',assessment))
        return item

    def status(self, item):
        row = self.db.execute('SELECT id,sha,state,assessment FROM flow31 WHERE id=?',(item,)).fetchone()
        if row is None: raise ValueError('Solicitud desconocida.')
        return dict(row)

    def approve(self, item, expected_sha, acknowledge_risk=False):
        if acknowledge_risk is not True: raise ValueError('Se requiere revisión explícita del operador.')
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            row = self.status(item)
            if row['sha'] != expected_sha or row['state'] != 'held' or row['assessment'] not in ('no_match','review'):
                raise ValueError('No autorizable: identidad, estado o análisis incompatible.')
            self.db.execute("UPDATE flow31 SET state='approved' WHERE id=?",(item,))

    def revoke(self, item):
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            row = self.status(item)
            if row['state'] not in ('held','approved'):raise ValueError('Solicitud ya consumida.')
            self.db.execute("UPDATE flow31 SET state='held' WHERE id=?",(item,))

    def restore_bytes(self, item):
        self.status(item)
        row = self.db.execute('SELECT sha,payload FROM flow31 WHERE id=?',(item,)).fetchone()
        data = bytes(row['payload'])
        if digest(data) != row['sha']:raise ValueError('Contenido retenido alterado.')
        # Recuperar una copia no autoriza ni ejecuta. No escribe un destino externo.
        return data

    def dispatch(self, item, runner):
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            row = self.status(item)
            if row['state'] != 'approved':return {'status':'blocked_in_managed_flow','runner_called':False}
            data = self.restore_bytes(item)
            # Consumir antes de ejecutar evita doble envío. Si hay caída, queda
            # dispatching: no reintentar automáticamente una acción incierta.
            self.db.execute("UPDATE flow31 SET state='dispatching' WHERE id=?",(item,))
        try:
            runner(data)
        except Exception:
            with self.db:self.db.execute("UPDATE flow31 SET state='failed' WHERE id=?",(item,))
            raise
        with self.db:self.db.execute("UPDATE flow31 SET state='completed' WHERE id=?",(item,))
        return {'status':'completed_authorized_action','runner_called':True,'safe':None}
