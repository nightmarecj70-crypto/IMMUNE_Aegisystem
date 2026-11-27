#!/usr/bin/env python3
"""Trabajo local en segundo plano con un supervisor y un auxiliar acotado."""
import argparse
import html
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from immune_local.batch_analysis import analyze_batch
from immune_local.local_setup import safe_directory
from immune_local.runtime import bounded_run

SCRIPT=Path(__file__).resolve()


def write_result(folder, data):
    # Sustituir el resumen de forma atómica; lectores ven una versión completa.
    temporary=folder/'result.tmp'
    temporary.write_text(json.dumps(data,indent=2),encoding='utf-8')
    temporary.replace(folder/'result.json')
    (folder/'report.html').write_text('<!doctype html><meta charset="utf-8"><title>IMMUNE Paso 7</title>'
        '<h1>IMMUNE · Paso 7 · Análisis por lotes</h1><pre>'+html.escape(json.dumps(data,indent=2,ensure_ascii=False))+
        '</pre><p>completed describe la ejecución, no protección aprobada. '
        'No hay código fuente en este informe.</p>',encoding='utf-8')


def read_small(path):
    with path.open('rb') as source:
        raw=source.read(131073)
    if len(raw)>131072:raise ValueError('Archivo de control demasiado grande.')
    return json.loads(raw)


def worker(folder):
    config=read_small(folder/'config.json')
    with (folder/'windows.jsonl').open('x',encoding='utf-8') as output:
        result=analyze_batch(config['files'],output,cancel=lambda:(folder/'cancel').exists(),
                            window_bytes=config['window_bytes'],overlap_bytes=config['overlap_bytes'])
    write_result(folder,result)


def supervise(folder):
    config=read_small(folder/'config.json')
    write_result(folder,{'status':'running','stage':'master_step_07_static_batch'})
    try:
        code,_=bounded_run([sys.executable,SCRIPT,'_worker','--job',folder],
                           timeout=config['timeout_seconds'],memory_mb=512,output_limit=65536)
        result=read_small(folder/'result.json')
        if code!=0 or result['status']=='running':
            raise ValueError('El auxiliar terminó sin un resultado completo.')
        result['requested_limits']={'worker_virtual_memory_mb':512,
            'worker_wall_seconds':config['timeout_seconds'],'max_chunks':2000,
            'max_report_bytes':4*1024*1024,'pause_per_chunk_seconds':0.01,
            'priority':'nice +10 requested'}
        write_result(folder,result)
    except (OSError,ValueError,TimeoutError) as exc:
        write_result(folder,{'status':'incomplete','stage':'master_step_07_static_batch',
            'reason':type(exc).__name__,'partial_records_usable':False,
            'samples_executed':False,'slm_run':False,'active_rules_changed':False})


def start_job(files,reports=Path('reports'),window_bytes=8192,overlap_bytes=512,timeout_seconds=45):
    if not 1<=len(files)<=32:raise ValueError('Selecciona de 1 a 32 archivos.')
    if not 64<=window_bytes<=12000 or not 0<=overlap_bytes<=window_bytes//4:
        raise ValueError('Ventana/solapamiento inválidos.')
    if not 1<=timeout_seconds<=300:raise ValueError('Tiempo: 1..300 segundos.')
    reports=Path(reports).absolute();reports.mkdir(parents=True,exist_ok=True)
    folder=Path(tempfile.mkdtemp(prefix='batch-master07-',dir=reports))
    config={'files':[str(Path(p).absolute()) for p in files],
            'window_bytes':window_bytes,'overlap_bytes':overlap_bytes,'timeout_seconds':timeout_seconds}
    # Configuración privada: contiene rutas locales, nunca se envía a servicios externos.
    (folder/'config.json').write_text(json.dumps(config),encoding='utf-8')
    write_result(folder,{'status':'queued','stage':'master_step_07_static_batch'})
    try:
        process=subprocess.Popen([sys.executable,SCRIPT,'_supervise','--job',str(folder)],
            stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
            start_new_session=True,shell=False)
    except OSError:
        write_result(folder,{'status':'incomplete','reason':'supervisor_start_failed'})
        raise
    # El PID es informativo: cancelar usa una marca, nunca mata un PID reutilizado.
    return folder,process


def main():
    parser=argparse.ArgumentParser(description='IMMUNE Paso 7: AST local por lotes, sin ejecución de muestras.')
    parser.add_argument('action',choices=['start','status','cancel','demo','_worker','_supervise'])
    parser.add_argument('--file',action='append',type=Path,default=[])
    parser.add_argument('--job',type=Path)
    parser.add_argument('--reports',type=Path,default=Path('reports'))
    parser.add_argument('--window-bytes',type=int,default=8192)
    parser.add_argument('--overlap-bytes',type=int,default=512)
    parser.add_argument('--timeout-seconds',type=int,default=45)
    args=parser.parse_args()
    try:
        if args.action in ('_worker','_supervise','status','cancel'):
            if not args.job:raise ValueError('Indica --job con la carpeta del trabajo.')
            folder=safe_directory(args.job)
            if args.action=='_worker':worker(folder);return 0
            if args.action=='_supervise':supervise(folder);return 0
            if args.action=='cancel':
                state=read_small(folder/'result.json')['status']
                if state in ('queued','running'):
                    (folder/'cancel').touch(exist_ok=True)
                print('Cancelación solicitada; revisa status para confirmar el resultado.')
                return 0
            print(json.dumps(read_small(folder/'result.json'),indent=2,ensure_ascii=False))
            print('Informe visual:',folder/'report.html');return 0
        files=args.file
        if args.action=='demo':
            args.reports.mkdir(parents=True,exist_ok=True)
            demo=Path(tempfile.mkdtemp(prefix='batch-demo-',dir=args.reports))
            control=demo/'control.py';control.write_text('def add(a, b):\n    return a + b\n',encoding='utf-8')
            review=demo/'review.py';review.write_text('def compute(user_input):\n    return eval(user_input)\n',encoding='utf-8')
            partial=demo/'partial.py';partial.write_text('text = "'+('a'*20000)+'"\n',encoding='utf-8')
            files=[control,review,partial]
        folder,process=start_job(files,args.reports,args.window_bytes,args.overlap_bytes,args.timeout_seconds)
        print('Trabajo:',folder);print('Supervisor PID (informativo):',process.pid)
        if args.action=='demo':
            # Solo la demostración espera: start devuelve la terminal inmediatamente.
            process.wait(timeout=args.timeout_seconds+10)
            result=read_small(folder/'result.json')
            print(json.dumps(result,indent=2,ensure_ascii=False))
            print('Informe visual:',folder/'report.html')
            return 0 if result['status']=='completed' else 1
        print('La terminal ya está disponible. Consulta con:')
        print('python batch_immune.py status --job '+str(folder))
        return 0
    except (OSError,ValueError,subprocess.TimeoutExpired) as exc:
        print('ERROR:',str(exc),file=sys.stderr);return 1

if __name__=='__main__':raise SystemExit(main())
