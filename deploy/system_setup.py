#!/usr/bin/env python3
"""Operaciones de sistema explícitas. Solo biblioteca estándar y rutas fijas."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import stat
import subprocess

SOURCE=Path('/usr/share/apparmor/extra-profiles/bwrap-userns-restrict')
TARGET=Path('/etc/apparmor.d/bwrap-userns-restrict')
PARSER='/usr/sbin/apparmor_parser'
PACKAGES=('python3','python3-venv','bubblewrap','strace','clamav','clamav-freshclam','apparmor','apparmor-profiles')


def dependency_commands():
    return [['/usr/bin/apt-get','update'],['/usr/bin/apt-get','install','--yes',*PACKAGES]]


def execute(argv):
    # Las herramientas de sistema imprimen su progreso; no crear una falsa aprobación.
    subprocess.run(argv,check=True,shell=False)


def trusted_profile(path):
    path=Path(path)
    for item in (path,*path.parents):
        if item.is_symlink():raise ValueError('Ruta de perfil con enlace; no se modifica.')
        info=item.stat()
        if info.st_uid!=0 or info.st_mode & 0o022:
            raise ValueError('El perfil y sus directorios deben pertenecer a root sin escritura de terceros.')
    if not stat.S_ISREG(path.stat().st_mode) or path.stat().st_size>200000:
        raise ValueError('Perfil de distribución no regular o demasiado grande.')
    raw=path.read_bytes()
    validate_profile_content(raw)
    return raw


def validate_profile_content(raw):
    text=raw.decode('utf-8')
    # No crear perfiles unconfined ni editar capacidades para sortear restricciones.
    required=('profile bwrap /usr/bin/bwrap','profile unpriv_bwrap','audit deny capability')
    if any(marker not in text for marker in required):
        raise ValueError('Perfil no reconocido: requiere revisión manual; no se reemplaza.')
    if re.search(r'\bflags\s*=\s*\([^)]*\bunconfined\b',text):raise ValueError('Perfil sin confinamiento no admitido automáticamente.')


def activate_profile(source=SOURCE,target=TARGET,runner=execute):
    source=Path(source);target=Path(target)
    disabled=target.parent/'disable'/target.name
    if disabled.exists() or disabled.is_symlink():raise ValueError('Perfil deshabilitado por el administrador; no se reactiva automáticamente.')
    existing=target.exists() or target.is_symlink()
    selected=target if existing else source
    raw=trusted_profile(selected)
    # Comprobar sintaxis antes de crear un archivo o cargar en el kernel.
    runner([PARSER,'--skip-kernel-load',str(selected)])
    if not existing:
        # El directorio destino también debe ser administrativo y seguro.
        for directory in (target.parent,*target.parent.parents):
            info=directory.lstat()
            if not stat.S_ISDIR(info.st_mode) or info.st_uid!=0 or info.st_mode & 0o022:
                raise ValueError('Directorio de perfiles inseguro.')
        fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o644)
        with os.fdopen(fd,'wb') as handle:handle.write(raw);handle.flush();os.fsync(handle.fileno())
    runner([PARSER,'--replace',str(target)])
    return {'status':'profile_loaded','created':not existing,'existing_profile_preserved':existing,
            'profile':str(target),'profile_sha256':hashlib.sha256(raw).hexdigest(),
            'runtime_sandbox_verified':False,'global_userns_restrictions_changed':False}


def require_root():
    if os.geteuid()!=0:raise ValueError('Esta operación requiere sudo; prepare/verify deben ejecutarse sin sudo.')


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['plan','install-deps','activate-apparmor'])
    args=p.parse_args(argv)
    try:
        if args.action=='plan':
            result={'status':'plan_only','dependency_commands':dependency_commands(),
                    'apparmor_source':str(SOURCE),'apparmor_target':str(TARGET),
                    'system_modified':False,'service_immune_installed':False}
        else:
            require_root()
            if args.action=='install-deps':
                os_release=Path('/etc/os-release').read_text()
                if not any(line in os_release.splitlines() for line in ('ID=ubuntu','ID=debian')):
                    raise ValueError('Instalación automática de paquetes solo para Ubuntu/Debian.')
                for command in dependency_commands():execute(command)
                result={'status':'dependencies_installed','runtime_verified':False,'packages':PACKAGES}
            else:result=activate_profile()
        print(json.dumps(result,ensure_ascii=True,indent=2));return 0
    except (OSError,ValueError,UnicodeError,subprocess.CalledProcessError) as exc:
        print(json.dumps({'status':'blocked','reason':str(exc),'runtime_verified':False}));return 1

if __name__=='__main__':raise SystemExit(main())
