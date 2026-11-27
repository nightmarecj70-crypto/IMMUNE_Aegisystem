"""Actualizar solo la instalación32 original comprobada; conservar código y estado."""
import argparse,grp,hashlib,json,os,pwd,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
DEST=Path('/opt/immune-lab32-r1')
UNIT=Path('/etc/systemd/system/immune-lab32.service')
WORKER_UNIT=Path('/etc/systemd/system/immune-exec32.service')
BACKUP=Path('/etc/immune-lab32/immune-lab32.service.before-r1')

def read_regular(path,root_owned=False):
    if any(p.is_symlink() for p in [path,*path.parents]) or not path.is_file():raise ValueError('Archivo enlazado o ausente: '+str(path))
    st=path.stat()
    if root_owned and (st.st_uid!=0 or st.st_mode&0o022):raise ValueError('Archivo instalado no protegido: '+str(path))
    data=path.read_bytes()
    if len(data)>1048576:raise ValueError('Archivo demasiado grande.')
    return data

def checked_sources():
    listed={line.split('  ',1)[1]:line.split('  ',1)[0] for line in read_regular(ROOT/'CHECKSUMS32R1.sha256').decode().splitlines()}
    paths=[ROOT/'service_entry.py',ROOT/'executor_entry.py',ROOT/'service_immune.py',ROOT/'deploy/immune-lab32.service',ROOT/'deploy/immune-exec32.service',*sorted((ROOT/'immune_local').glob('*.py'))]
    files={}
    for path in paths:
        data=read_regular(path)
        if hashlib.sha256(data).hexdigest()!=listed.get(str(path.relative_to(ROOT))):raise ValueError('Fuente cambió: '+str(path))
        files[path.relative_to(ROOT)]=data
    return files

def validate_previous(mapping,code_root,unit,root_owned=True):
    for relative,expected in mapping.items():
        path=unit if relative=='deploy/immune-lab32.service' else code_root/relative
        if hashlib.sha256(read_regular(path,root_owned)).hexdigest()!=expected:raise ValueError('Instalación anterior distinta: '+str(path))

def write_new(path,data,mode=0o644):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,mode)
    with os.fdopen(fd,'wb') as out:out.write(data);out.flush();os.fsync(out.fileno())
    os.chmod(path,mode)

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--apply',action='store_true');args=parser.parse_args()
    print(json.dumps({'broker_user':'immune32','executor_user':'immune32exec','new_code':str(DEST),'broker_proc_protections':'preserved',
      'executor_proc_masking':'disabled_in_executor_only','previous_code_and_state_preserved':True,'applied':args.apply},ensure_ascii=False,indent=2),flush=True)
    if not args.apply:print('Solo plan. Aplicación explícita con sudo y --apply.');return 0
    if os.getuid()!=0:raise ValueError('Actualizar con sudo; no ejecutar muestras como root.')
    files=checked_sources();mapping=json.loads(read_regular(ROOT/'BASE32_INSTALL.json'))
    validate_previous(mapping,Path('/opt/immune-lab32'),UNIT)
    operator=json.loads(read_regular(Path('/etc/immune-lab32/operator.json'),True))
    if set(operator)!={'operator_uid'} or type(operator['operator_uid']) is not int or operator['operator_uid']<=0:raise ValueError('Operador incompatible.')
    broker=pwd.getpwnam('immune32')
    if broker.pw_uid==0:raise ValueError('Broker no puede ser root.')
    for path in (DEST,WORKER_UNIT,BACKUP,Path('/run/immune-exec32')):
        if path.exists() or any(p.is_symlink() for p in [path,*path.parents]):raise ValueError('Destino existente o enlazado: '+str(path))
    for getter in (pwd.getpwnam,grp.getgrnam):
        try:getter('immune32exec')
        except KeyError:pass
        else:raise ValueError('Cuenta/grupo executor existentes: no reutilizar automáticamente.')
    if not Path('/run/systemd/system').is_dir():raise ValueError('systemd no está activo.')
    for name in ('useradd','systemctl','systemd-analyze','bwrap','strace'):
        if shutil.which(name) is None:raise ValueError('Dependencia ausente: '+name)
    DEST.mkdir(mode=0o755);(DEST/'immune_local').mkdir(mode=0o755);(DEST/'deploy').mkdir(mode=0o755)
    for directory in (DEST,DEST/'immune_local',DEST/'deploy'):os.chmod(directory,0o755)
    for relative,data in files.items():write_new(DEST/relative,data)
    subprocess.run(['systemd-analyze','verify',str(DEST/'deploy/immune-lab32.service'),str(DEST/'deploy/immune-exec32.service')],check=True)
    subprocess.run(['useradd','--system','--user-group','--no-create-home','--home-dir','/nonexistent','--shell','/usr/sbin/nologin','immune32exec'],check=True)
    write_new(BACKUP,read_regular(UNIT,True))
    write_new(WORKER_UNIT,files[Path('deploy/immune-exec32.service')])
    replacement=UNIT.with_name('immune-lab32.service.r1-new')
    write_new(replacement,files[Path('deploy/immune-lab32.service')])
    subprocess.run(['systemctl','stop','immune-lab32.service'],check=True)
    os.replace(replacement,UNIT)
    subprocess.run(['systemctl','daemon-reload'],check=True)
    subprocess.run(['systemctl','enable','--now','immune-exec32.service'],check=True)
    subprocess.run(['systemctl','enable','--now','immune-lab32.service'],check=True)
    print('Actualizado. Ejecutar verificación y controles desde el operador normal. Aislamiento aún requiere comprobación en esta VM.')
    return 0
if __name__=='__main__':
    try:raise SystemExit(main())
    except (OSError,ValueError,KeyError,subprocess.CalledProcessError) as exc:
        print('ERROR:',str(exc),file=sys.stderr);print('No se eliminan estados ni cuentas. Conservar diagnóstico y consultar guía de recuperación.',file=sys.stderr);raise SystemExit(1)
