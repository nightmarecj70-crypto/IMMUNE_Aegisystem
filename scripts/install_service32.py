"""Instalación explícita en VM: rutas nuevas, cuenta dedicada y código root-owned."""
import argparse,grp,hashlib,json,os,pwd,shutil,subprocess,sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DEST=Path('/opt/immune-lab32')
CONFIG=Path('/etc/immune-lab32')
UNIT=Path('/etc/systemd/system/immune-lab32.service')

def source_files(root):
    files=[root/'service_entry.py',root/'service_immune.py',root/'deploy/immune-lab32.service',*sorted((root/'immune_local').glob('*.py'))]
    result={}
    listed={line.split('  ',1)[1]:line.split('  ',1)[0] for line in (root/'CHECKSUMS32.sha256').read_text().splitlines()}
    for path in files:
        if any(p.is_symlink() for p in [path,*path.parents]) or not path.is_file():raise ValueError('Fuente enlazada o ausente.')
        data=path.read_bytes()
        if len(data)>1048576 or hashlib.sha256(data).hexdigest()!=listed.get(str(path.relative_to(root))):raise ValueError('Fuente distinta de la entrega.')
        result[path.relative_to(root)]=data
    return result

def write_new(path,data,mode=0o644):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,mode)
    with os.fdopen(fd,'wb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
    os.chmod(path,mode)

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--operator',required=True);parser.add_argument('--apply',action='store_true');args=parser.parse_args()
    operator=pwd.getpwnam(args.operator)
    if operator.pw_uid==0:raise ValueError('Operador debe ser usuario normal.')
    plan={'account':'immune32','operator':args.operator,'operator_uid':operator.pw_uid,'code':str(DEST),'config':str(CONFIG),'unit':str(UNIT),'starts_service':True,'opens_internet':False,'scope':'fixed_benign_controls_only','root_resistant':False}
    print(json.dumps(plan,ensure_ascii=False,indent=2),flush=True)
    if not args.apply:print('Solo plan. --apply requiere sudo y modifica el sistema de esta VM.');return 0
    raise ValueError('Esta corrección actualiza una instalación32 existente: usar update_service32.py. No iniciar una instalación nueva con este script histórico.')
    data=source_files(ROOT)
    # No reemplazar cuentas, instalaciones o estados anteriores.
    for path in (DEST,CONFIG,UNIT,Path('/var/lib/immune-lab32'),Path('/run/immune-lab32')):
        if any(part.is_symlink() for part in [path,*path.parents]):raise ValueError('Destino enlazado: '+str(path))
        if path.exists():raise ValueError('Destino existente: '+str(path))
    try:pwd.getpwnam('immune32')
    except KeyError:pass
    else:raise ValueError('Cuenta immune32 existente: no reutilizar automáticamente.')
    try:grp.getgrnam('immune32')
    except KeyError:pass
    else:raise ValueError('Grupo immune32 existente: no reutilizar automáticamente.')
    if not Path('/run/systemd/system').is_dir():raise ValueError('systemd no está activo.')
    for command in ('useradd','systemctl','systemd-analyze','bwrap','strace'):
        if shutil.which(command) is None:raise ValueError('Dependencia ausente: '+command)
    subprocess.run(['useradd','--system','--user-group','--no-create-home','--home-dir','/nonexistent','--shell','/usr/sbin/nologin','immune32'],check=True)
    DEST.mkdir(mode=0o755);CONFIG.mkdir(mode=0o755);(DEST/'immune_local').mkdir(mode=0o755)
    for directory in (DEST,CONFIG,DEST/'immune_local'):os.chmod(directory,0o755)
    for relative,raw in data.items():
        if str(relative)=='deploy/immune-lab32.service':continue
        write_new(DEST/relative,raw)
    write_new(CONFIG/'operator.json',json.dumps({'operator_uid':operator.pw_uid}).encode('utf-8'))
    # Verificar sintaxis sin ejecutar el servicio antes de habilitar.
    temporary=CONFIG/'immune-lab32.service'
    write_new(temporary,data[Path('deploy/immune-lab32.service')])
    subprocess.run(['systemd-analyze','verify',str(temporary)],check=True)
    write_new(UNIT,data[Path('deploy/immune-lab32.service')])
    subprocess.run(['systemctl','daemon-reload'],check=True)
    subprocess.run(['systemctl','enable','--now','immune-lab32.service'],check=True)
    print('Instalado; verificar estado e aislamiento desde tu usuario. Instalación no acredita protección general.')
    return 0

if __name__=='__main__':
    try:raise SystemExit(main())
    except (OSError,ValueError,KeyError,subprocess.CalledProcessError) as exc:
        print('ERROR:',str(exc),file=sys.stderr);print('Si hubo cambios parciales, conservar diagnóstico. No se borran cuentas ni datos automáticamente.',file=sys.stderr);raise SystemExit(1)
