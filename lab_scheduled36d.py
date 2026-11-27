"""Arranque separado, consulta y parada cooperativa de controles benignos."""
import argparse,fcntl,hashlib,importlib.util,json,os,subprocess,sys,tempfile,time
from pathlib import Path
from immune_local.integrated_lab import hashes
from immune_local.scheduled_soak import run,pilot_valid
ROOT=Path(__file__).resolve().parent

def private_job(value):
 path=value.absolute()
 path.relative_to(ROOT/'reports')
 for part in [path,*path.parents]:
  if part.is_symlink():raise ValueError('Ruta con enlace no admitida.')
 if not path.is_dir() or path.stat().st_uid!=os.getuid() or path.stat().st_mode&0o022:
  raise ValueError('Trabajo debe ser privado y de este usuario.')
 return path

def main():
 os.umask(0o077)
 p=argparse.ArgumentParser();sub=p.add_subparsers(dest='action',required=True)
 start=sub.add_parser('start');start.add_argument('--config',type=Path,required=True);start.add_argument('--hours',type=int,choices=[48]);start.add_argument('--pilot',type=Path)
 for name in ('status','stop','_worker'):
  q=sub.add_parser(name);q.add_argument('--job',type=Path,required=True)
 a=p.parse_args()
 if os.getuid()==0:raise ValueError('Ejecutar desde el usuario normal, sin sudo.')
 if a.action=='start':
  if importlib.util.find_spec('selenium') is None:raise ValueError('Activa el venv con Selenium del Paso36B.')
  if not Path('/snap/bin/geckodriver').exists():raise ValueError('Falta geckodriver.')
  config=a.config.resolve(strict=True)
  if not config.is_file() or config.stat().st_size>65536:raise ValueError('Configuración no válida.')
  json.loads(config.read_text());digest=hashlib.sha256(config.read_bytes()).hexdigest()
  if a.hours:
   if not a.pilot:raise ValueError('48 horas requieren --pilot con evidencia aprobada.')
   evidence=json.loads((private_job(a.pilot)/'report.json').read_text())
   if not pilot_valid(evidence,hashes(),digest):raise ValueError('Piloto no aprobado o código/configuración diferentes.')
  (ROOT/'reports').mkdir(exist_ok=True,mode=0o700)
  job=Path(tempfile.mkdtemp(prefix='scheduled36d-',dir=ROOT/'reports'))
  settings={'seconds':172800 if a.hours else 300,'interval':600 if a.hours else 0,'slm_config':str(config),'config_sha256':digest}
  (job/'settings.json').write_text(json.dumps(settings))
  with (job/'supervisor.log').open('x') as log:
   subprocess.Popen([sys.executable,str(Path(__file__)),'_worker','--job',str(job)],stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
  print('Trabajo:',job);print('Consultar: python lab_scheduled36d.py status --job',job)
 elif a.action=='_worker':
  job=private_job(a.job)
  # Un solo supervisor de este proyecto; no se termina ningún servicio instalado.
  lock=ROOT/'reports'/'scheduled36d.lock'
  fd=os.open(lock,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
  with os.fdopen(fd,'w') as stream:
   try:fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
   except BlockingIOError:
    (job/'report.json').write_text(json.dumps({'status':'blocked','reason':'Otro supervisor activo.'}));return 1
   result=run(job,json.loads((job/'settings.json').read_text()))
   return 0 if result['status'] in ('short_scheduled_scope_completed','completed_48h_scheduled_scope') else 1
 else:
  job=private_job(a.job)
  if a.action=='stop':
   (job/'stop.request').touch(mode=0o600,exist_ok=True);print('Parada solicitada; consulta el estado final.')
  elif (job/'report.json').exists():
   data=json.loads((job/'report.json').read_text())
   if data.get('status')=='running':data['heartbeat_recent']=0<=time.time()-data.get('heartbeat_unix',0)<30
   print(json.dumps(data,indent=2,ensure_ascii=False))
  else:print('Iniciando; consulta supervisor.log si no aparece evidencia.')
 return 0
if __name__=='__main__':
 try:raise SystemExit(main())
 except Exception as exc:print('ERROR:',str(exc),file=sys.stderr);raise SystemExit(1)
