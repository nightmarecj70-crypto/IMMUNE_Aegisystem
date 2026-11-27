"""Cuarentena explícita dentro del inbox privado; nunca acepta rutas externas."""
import os
import re
import stat
import uuid
from .storage import read_bounded, digest
from .clamav import ClamAVScanner


def item_path(store, item_id):
    if not re.fullmatch('[a-f0-9]{32}',item_id):
        raise ValueError('Identificador inválido')
    return store.root/'quarantine'/item_id


def restore(store, item_id):
    row = store.db.execute('SELECT * FROM quarantine WHERE id=?',(item_id,)).fetchone()
    if row is None or row['status'] in ('purged','restored'):
        raise ValueError('Elemento no restaurable')
    source = item_path(store,item_id)
    info = source.lstat()
    if not stat.S_ISREG(info.st_mode):
        raise ValueError('Objeto retenido no regular')
    if row['sha256'] and digest(read_bounded(source)) != row['sha256']:
        raise ValueError('La copia retenida cambió; no se restaura automáticamente')
    target = store.root/'inbox'/row['name']
    # Crear enlace falla si existe destino. Nunca se reemplaza un documento.
    os.link(source,target,follow_symlinks=False)
    source.unlink()
    with store.db:
        store.db.execute("UPDATE quarantine SET status='restored' WHERE id=?",(item_id,))
    store.event('restored',{'id':item_id})
    return {'id':item_id,'status':'restored','path':str(target)}


def quarantine(store,name,scanner=None):
    if not name or name in ('.','..') or '/' in name or '\\' in name:
        raise ValueError('Indica solo el nombre de un archivo del inbox')
    source = store.root/'inbox'/name
    info = source.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1:
        raise ValueError('Se rechazan enlaces y archivos especiales')
    item_id = uuid.uuid4().hex
    destination = item_path(store,item_id)
    # Registrar antes de mover permite localizar el objeto tras una interrupción.
    with store.db:
        store.db.execute('INSERT INTO quarantine VALUES(?,?,?,?)',(item_id,name,'','prepared'))
    os.rename(source,destination)
    try:
        data = read_bounded(destination)
        result = (scanner or ClamAVScanner()).scan(data)
        confirmed = result.status=='matched' and result.sha256==digest(data) and bool(result.signature)
        with store.db:
            store.db.execute('UPDATE quarantine SET sha256=?,status=? WHERE id=?',
                             (digest(data),'quarantined' if confirmed else 'held_review',item_id))
        store.event('quarantine_scan',{'id':item_id,'status':result.status,'sha256':digest(data)})
        if result.status=='no_match':
            return restore(store,item_id)
        return {'id':item_id,'status':'quarantined' if confirmed else 'held_review','scan':result.to_dict(),
                'detail':'Error o incertidumbre conserva el archivo para restauración; nunca lo borra'}
    except Exception:
        # El archivo sigue en quarantine/id; inventory muestra el registro preparado.
        raise


def purge(store,item_id,confirmation):
    if confirmation!=item_id:
        raise ValueError('La confirmación debe ser el mismo ID')
    row = store.db.execute('SELECT * FROM quarantine WHERE id=?',(item_id,)).fetchone()
    if not row or row['status']!='quarantined':
        raise ValueError('Solo se elimina una coincidencia retenida')
    path = item_path(store,item_id)
    if digest(read_bounded(path))!=row['sha256']:
        raise ValueError('El archivo retenido cambió; se rechaza la eliminación')
    store.event('purge_requested',{'id':item_id,'sha256':row['sha256']})
    path.unlink()
    with store.db:
        store.db.execute("UPDATE quarantine SET status='purged' WHERE id=?",(item_id,))
    return {'id':item_id,'status':'purged','recoverable':False}
