"""Paso 26: iniciar, consultar y detener ensayos locales benignos."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from immune_local.local_setup import safe_directory
from immune_local.soak_lab import run_job,validate_config,read_json,save_report
ROOT=Path(__file__).resolve().parent

def job_path(path):
    path=safe_directory(path);path.relative_to((ROOT/'reports').resolve())
    validate_config(read_json(path/'config.json'));return path

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('start','status','stop','_worker'))
    parser.add_argument('--job',type=Path)
    group=parser.add_mutually_exclusive_group()
    group.add_argument('--hours',type=int,choices=(48,))
    group.add_argument('--smoke-seconds',type=int)
    args=parser.parse_args()
    try:
        if args.action=='start':
            duration=args.smoke_seconds if args.smoke_seconds is not None else 172800
            if args.smoke_seconds is not None and not 1<=duration<=300:raise ValueError('Prueba corta: 1–300 segundos.')
            config=validate_config({'duration_seconds':duration,'interval_seconds':5 if duration==172800 else .2,
                                    'sample_seconds':60 if duration==172800 else 1})
            parent=safe_directory(ROOT/'reports');parent.mkdir(mode=0o700,exist_ok=True)
            folder=Path(tempfile.mkdtemp(prefix='soak-master26-',dir=parent))
            (folder/'config.json').write_text(json.dumps(config))
            save_report(folder,{'stage':'master_step_26_soak','status':'starting',
                                'requested_seconds':duration,'forty_eight_hours_completed':False,'heartbeat_unix':time.time()})
            # Solo nuestro auxiliar fijo, sin shell ni comandos aportados por el usuario.
            with (folder/'worker.log').open('x') as log:
                process=subprocess.Popen([sys.executable,str(ROOT/'lab_soak.py'),'_worker','--job',str(folder)],
                    stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True,close_fds=True)
            print('Trabajo:',folder);print('PID informativo:',process.pid)
            print('Duración solicitada:',duration,'segundos. La terminal queda disponible.')
            print('Consultar: python lab_soak.py status --job '+str(folder))
            print('Detener: python lab_soak.py stop --job '+str(folder));return 0
        if args.job is None:parser.error('Falta --job con la carpeta del trabajo.')
        folder=job_path(args.job)
        if args.action=='_worker':
            result=run_job(folder,read_json(folder/'config.json'))
            return 0 if result['status'] in ('short_run_completed','completed_48h_in_scope') else 1
        if args.action=='stop':
            try:
                fd=os.open(folder/'stop.request',os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600);os.close(fd)
            except FileExistsError:pass
            print('Parada solicitada. Consulta status para confirmar cancelled; no equivale a completar el ensayo.');return 0
        report=read_json(folder/'report.json');heartbeat=report.get('heartbeat_unix')
        if report.get('status') in ('starting','running'):
            report['evidence_freshness']='unknown' if heartbeat is None else ('stale_check_worker_log' if time.time()-heartbeat>180 else 'recent')
        print(json.dumps(report,ensure_ascii=False,indent=2));print('Informe visual:',folder/'report.html');return 0
    except (OSError,ValueError) as error:print('ERROR:',str(error));return 1
if __name__=='__main__':raise SystemExit(main())
