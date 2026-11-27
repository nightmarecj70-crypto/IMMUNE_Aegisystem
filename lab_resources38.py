"""Plan o medición corta local: no instala servicios ni ejecuta motores."""
import argparse
from dataclasses import asdict
import hashlib
import html
import json
import os
from pathlib import Path
import tempfile
from immune_local.platform37 import Profile
from immune_local.resource_policy38 import Budget
from immune_local.resource_lab38 import measure

ROOT = Path(__file__).resolve().parent

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', action='store_true')
    parser.add_argument('--seconds', type=int, default=10, help='Carga fija, entre 1 y 3600 segundos; por defecto 10.')
    parser.add_argument('--reports', type=Path, default=ROOT/'reports')
    args = parser.parse_args(argv)
    if not 1 <= args.seconds <= 3600: parser.error('--seconds: entre 1 y 3600.')
    if not args.run:
        print(json.dumps({'stage':'master_step_38_plan', 'status':'plan_only', 'budget':asdict(Budget()),
                          'engines_run':False, 'thermal_safety_validated':False}, indent=2))
        return 0
    folder = None
    try:
        if not Profile.current().eligible:
            raise ValueError('Se requiere perfil Linux x86-64/ARM64 de 64 bits; no hay backend móvil.')
        if os.geteuid() == 0: raise ValueError('Ejecutar como usuario normal, sin sudo.')
        os.umask(0o077)
        parent = args.reports.absolute()
        if any(p.is_symlink() for p in (parent,*parent.parents)):
            raise ValueError('Salida con enlaces rechazada.')
        parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        info = parent.stat()
        if info.st_uid != os.getuid() or info.st_mode & 0o022:
            raise ValueError('Salida debe pertenecer al usuario sin escritura de terceros.')
        folder = Path(tempfile.mkdtemp(prefix='resources38-',dir=parent))
        names = ('lab_resources38.py','resource_worker38.py','immune_local/resource_lab38.py','immune_local/resource_policy38.py')
        before = {name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in names}
        report = measure(args.seconds)
        report['implementation_sha256'] = before
        report['implementation_unchanged'] = all(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==value for name,value in before.items())
        if not report['implementation_unchanged']:
            report['status']='failed_or_interrupted'; report['errors'].append('Código modificado durante la prueba.')
        from immune_local.clamav_validation import write_private
        text=json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False)
        write_private(folder/'report.json',text)
        write_private(folder/'report.html','<!doctype html><meta charset="utf-8"><h1>IMMUNE · Paso 38</h1><p>Medición limitada; temperatura del host no validada.</p><pre>'+html.escape(text)+'</pre>')
        print(json.dumps({key:value for key,value in report.items() if key not in ('samples','jobs','implementation_sha256')},indent=2,ensure_ascii=False))
        print('Evidencia:',folder/'report.json')
        print('Informe visual:',folder/'report.html')
        return 0 if report['status'].startswith(('short_scope_completed','sustained_fixed_scope_completed')) else 1
    except (OSError,ValueError) as exc:
        print('ERROR:',str(exc));
        if folder:print('Carpeta de esta ejecución:',folder)
        return 1
if __name__=='__main__':raise SystemExit(main())
