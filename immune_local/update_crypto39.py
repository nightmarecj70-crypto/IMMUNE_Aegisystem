"""Ed25519 mediante OpenSSL3 del sistema; claves privadas nunca se registran."""
import hashlib
import os
from pathlib import Path
import stat
import subprocess
import tempfile

PROJECT = Path(__file__).resolve().parents[1]
DER_PREFIX = bytes.fromhex('302a300506032b6570032100')

class UpdateError(ValueError):pass

def read_file(path, limit, private=False):
    path = Path(path).absolute()
    if any(p.is_symlink() for p in (path,*path.parents)):
        raise UpdateError('Ruta con enlace rechazada.')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > limit:
            raise UpdateError('Archivo irregular, enlazado o excesivo.')
        if private and (before.st_uid != os.getuid() or before.st_mode & 0o077):
            raise UpdateError('Archivo privado debe pertenecer al usuario con permisos0600.')
        raw = stream.read(limit+1); after = os.fstat(stream.fileno())
        if len(raw) > limit or (before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(after.st_size,after.st_mtime_ns,after.st_ctime_ns):
            raise UpdateError('Archivo cambió durante la lectura.')
    return raw

def private_directory(path):
    path = Path(path).absolute()
    if any(p.is_symlink() for p in (path,*path.parents)):raise UpdateError('Directorio con enlace rechazado.')
    path.mkdir(parents=True,exist_ok=True,mode=0o700)
    info=path.stat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode & 0o077:
        raise UpdateError('Se requiere directorio privado0700 de este usuario.')
    return path

def write_new(path, data):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())

def openssl(arguments):
    # Comandos cerrados del módulo; sin shell, red, configuración ni variables del usuario.
    with tempfile.TemporaryFile() as output,tempfile.TemporaryFile() as errors:
        try:
            result=subprocess.run(['/usr/bin/openssl',*map(str,arguments)],stdin=subprocess.DEVNULL,
                stdout=output,stderr=errors,timeout=10,check=False,
                env={'PATH':'/usr/bin:/bin','LANG':'C','LC_ALL':'C'})
        except (OSError,subprocess.SubprocessError) as exc:
            raise UpdateError('OpenSSL ausente o plazo criptográfico excedido.') from exc
        output.seek(0);raw=output.read(65537)
    if result.returncode or len(raw)>65536:raise UpdateError('OpenSSL no completó la operación solicitada.')
    return raw

def public_id(der):
    if type(der) is not bytes or len(der)!=44 or not der.startswith(DER_PREFIX):
        raise UpdateError('Solo clave pública Ed25519 DER canónica.')
    return hashlib.sha256(der).hexdigest()

def public_from_private(key):
    if Path(key).resolve(strict=False).is_relative_to(PROJECT):raise UpdateError('Clave privada dentro del proyecto rechazada.')
    secret=read_file(key,2048,True)
    with tempfile.TemporaryDirectory(prefix='immune39-key-read-') as temp:
        path=Path(temp)/'private.pem';write_new(path,secret)
        der=openssl(['pkey','-in',path,'-pubout','-outform','DER'])
    public_id(der);return der

def generate_key(directory):
    directory=Path(directory).absolute()
    if directory.resolve(strict=False).is_relative_to(PROJECT):raise UpdateError('Las claves privadas deben quedar fuera del proyecto.')
    directory=private_directory(directory)
    private=directory/'private.pem';public=directory/'public.der'
    if private.exists() or public.exists():raise UpdateError('No sobrescribir claves existentes.')
    secret=openssl(['genpkey','-algorithm','ED25519'])
    write_new(private,secret);der=public_from_private(private);write_new(public,der)
    return private,public,public_id(der)

def sign(key, message):
    if Path(key).resolve(strict=False).is_relative_to(PROJECT):raise UpdateError('Clave privada dentro del proyecto rechazada.')
    secret=read_file(key,2048,True)
    with tempfile.TemporaryDirectory(prefix='immune39-sign-') as temp:
        root=Path(temp);write_new(root/'key.pem',secret);write_new(root/'message',message)
        signature=openssl(['pkeyutl','-sign','-rawin','-inkey',root/'key.pem','-in',root/'message'])
    if len(signature)!=64:raise UpdateError('Firma Ed25519 de tamaño incorrecto.')
    return signature

def verify(der, message, signature):
    public_id(der)
    if type(signature) is not bytes or len(signature)!=64:raise UpdateError('Firma incorrecta.')
    with tempfile.TemporaryDirectory(prefix='immune39-verify-') as temp:
        root=Path(temp);write_new(root/'public.der',der);write_new(root/'message',message);write_new(root/'signature',signature)
        openssl(['pkeyutl','-verify','-rawin','-pubin','-keyform','DER','-inkey',root/'public.der',
                 '-in',root/'message','-sigfile',root/'signature'])
