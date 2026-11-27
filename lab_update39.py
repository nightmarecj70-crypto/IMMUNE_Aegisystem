"""Paso39 local: demo, claves externas, paquetes fuente y almacén de laboratorio."""
import argparse
import html
import json
import os
from pathlib import Path
import sys
import tempfile
from immune_local import update_crypto39 as crypto
from immune_local import signed_package39 as package
from immune_local import update_store39 as store
from immune_local.update_demo39 import run_demo
ROOT=Path(__file__).resolve().parent

def source_files():
    result={}
    extensions={'.py','.md','.json','.txt','.sh','.service','.html','.js','.css','.sha256'}
    for path in sorted(ROOT.rglob('*')):
        parts=path.relative_to(ROOT).parts
        if any(p.startswith('.') or p in ('reports','venv','__pycache__','node_modules','dist','dist39','build') for p in parts):continue
        if path.is_symlink():raise crypto.UpdateError('Enlace en la fuente: revisar antes de empaquetar.')
        if not path.is_file() or '.local.' in path.name or path.name=='MANIFEST.sha256':continue
        if path.suffix not in extensions and path.name!='LICENSE':continue
        name=str(path.relative_to(ROOT));package.safe_name(name)
        result[name]=crypto.read_file(path,package.MAX_FILE)
    return result

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='action',required=True)
    demo=sub.add_parser('demo');demo.add_argument('--reports',type=Path,default=ROOT/'reports')
    key=sub.add_parser('keygen');key.add_argument('--directory',type=Path,required=True)
    build=sub.add_parser('build');build.add_argument('--key',type=Path,required=True);build.add_argument('--sequence',type=int,required=True);build.add_argument('--output',type=Path,required=True)
    init=sub.add_parser('init');init.add_argument('--store',type=Path,required=True);init.add_argument('--public-key',type=Path,required=True)
    for name in ('verify','install'):
        p=sub.add_parser(name);p.add_argument('--store',type=Path,required=True);p.add_argument('--package',type=Path,required=True)
    for name in ('status','rollback'):
        p=sub.add_parser(name);p.add_argument('--store',type=Path,required=True)
    rotate=sub.add_parser('rotate');rotate.add_argument('--store',type=Path,required=True);rotate.add_argument('--issuer-key',type=Path,required=True);rotate.add_argument('--new-public-key',type=Path,required=True);rotate.add_argument('--output',type=Path,required=True);rotate.add_argument('--revoke',action='append',default=[])
    apply=sub.add_parser('apply-rotation');apply.add_argument('--store',type=Path,required=True);apply.add_argument('--packet',type=Path,required=True)
    sub.add_parser('plan')
    args=parser.parse_args(argv)
    if args.action=='plan':
        print('Plan39: firma Ed25519, archivos fuente y almacén nuevo de laboratorio. No se ejecutó nada.');return 0
    try:
        if sys.platform!='linux' or os.geteuid()==0:raise crypto.UpdateError('Usa Linux como usuario normal, sin sudo.')
        os.umask(0o077)
        if args.action=='demo':
            # reports puede ser0755 propio; la carpeta de cada ejecución se crea0700.
            parent=args.reports.absolute()
            if any(p.is_symlink() for p in (parent,*parent.parents)):raise crypto.UpdateError('Salida con enlaces rechazada.')
            parent.mkdir(parents=True,exist_ok=True,mode=0o700)
            if parent.stat().st_uid!=os.getuid() or parent.stat().st_mode&0o022:raise crypto.UpdateError('Salida no privada del operador.')
            folder=Path(tempfile.mkdtemp(prefix='updates39-',dir=parent));report=run_demo(folder)
            raw=json.dumps(report,indent=2,ensure_ascii=False)
            crypto.write_new(folder/'report.json',raw.encode());crypto.write_new(folder/'report.html',('<!doctype html><meta charset="utf-8"><h1>IMMUNE · Paso39</h1><pre>'+html.escape(raw)+'</pre>').encode())
            print(raw);print('Evidencia:',folder/'report.json');return 0 if report['status']=='passed_fixed_laboratory_demo' else 1
        if args.action=='keygen':
            private,public,ident=crypto.generate_key(args.directory)
            report={'status':'laboratory_key_created','private_path':str(private),'public_path':str(public),'key_id':ident,'publisher_authenticated':False}
        elif args.action=='build':
            raw=package.make_package(source_files(),args.sequence,args.key)
            if args.output.suffix!='.zip':raise crypto.UpdateError('Usar un archivo.zip nuevo.')
            crypto.private_directory(args.output.absolute().parent)
            crypto.write_new(args.output,raw);report={'status':'signed_source_package_created','path':str(args.output),'sha256':package.sha(raw),'commercial_release_ready':False}
        elif args.action=='init':report=store.init_store(args.store,crypto.read_file(args.public_key,128))
        elif args.action=='verify':
            with store.locked(args.store) as root:
                manifest,_=package.verify_package(crypto.read_file(args.package,package.MAX_ARCHIVE),store.load_trust(root));state=store.load_state(root)
                if manifest['sequence']<=state['highest_sequence']:raise crypto.UpdateError('Secuencia vieja o repetida.')
                if manifest['schema']!=state['schema'] or store.data_schema(root)!=manifest['schema']:raise crypto.UpdateError('Esquema incompatible.')
                report={'status':'verified_for_laboratory_install','sequence':manifest['sequence'],'key_id':manifest['key_id'],'publisher_independently_authenticated':False}
        elif args.action=='install':report=store.install(args.store,args.package)
        elif args.action=='rollback':report=store.rollback(args.store)
        elif args.action=='status':report=store.status(args.store)
        elif args.action=='rotate':
            packet=store.rotation_packet(args.store,args.issuer_key,crypto.read_file(args.new_public_key,128),args.revoke)
            crypto.private_directory(args.output.absolute().parent);crypto.write_new(args.output,packet);report={'status':'rotation_packet_signed_not_applied'}
        else:report=store.apply_rotation(args.store,crypto.read_file(args.packet,8192))
        print(json.dumps(report,indent=2,ensure_ascii=False));return 0
    except (OSError,ValueError) as exc:
        print(json.dumps({'status':'blocked','error':type(exc).__name__,'detail':str(exc)[:1000],'commercial_release_ready':False},ensure_ascii=False));return 1
if __name__=='__main__':raise SystemExit(main())
