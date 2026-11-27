"""Supervisor acotado: fases periódicas, latidos y fallo visible."""
import html,json,os,signal,subprocess,sys,time
from pathlib import Path
from .integrated_lab import hashes,sample_owned,stop_owned



def gap_detail(monotonic_delta, wall_delta, phase):
 # Describir el intervalo observado no permite atribuir su causa a suspensión o carga.
 if monotonic_delta <= 20 and 0 <= wall_delta <= 20:
  return None
 return {'monotonic_delta_seconds':round(monotonic_delta,4),
         'wall_delta_seconds':round(wall_delta,4),'phase':phase,
         'cause_verified':False}

def classification(seconds,cycles,errors,gaps,cancelled):
 if cancelled:return 'cancelled'
 if errors or gaps:return 'failed_or_interrupted'
 if cycles<2:return 'insufficient_cycles'
 return 'completed_48h_scheduled_scope' if seconds>=172800 else 'short_scheduled_scope_completed'

def run(folder,config):
 root=Path(__file__).resolve().parents[1];duration=config['seconds'];start=time.monotonic();frozen=hashes();ledger={};last=start;last_wall=time.time();cycles=0;errors=[];gaps=0;cancelled=False;active=None
 report={'stage':'master_step_36d_scheduled_stack','status':'running','requested_seconds':duration,'cycles_completed':0,'forty_eight_hours_completed':False,'full_stack_validated':False,'source_sha256':frozen,'config_sha256':config['config_sha256'],'errors':errors,'observation_gaps':0,'gap_events':[],'gap_events_truncated':False,'sampled_peak_rss_mib':None,'commercial_release_ready':False,'production_worker_crash_recovery_validated':False}
 def heartbeat(phase):
  nonlocal last,last_wall,gaps
  now=time.monotonic()
  wall=time.time()
  detail=gap_detail(now-last,wall-last_wall,phase)
  if detail is not None:
   gaps+=1
   if len(report['gap_events'])<20:report['gap_events'].append(detail)
   else:report['gap_events_truncated']=True
  last_wall=wall
  last=now;report.update(phase=phase,elapsed_monotonic_seconds=round(now-start,3),heartbeat_unix=time.time(),cycles_completed=cycles,observation_gaps=gaps)
  if active is not None and active.poll() is None:
   metric=sample_owned([active],ledger);value=metric.get('rss_sum_mib')
   if value is not None:report['sampled_peak_rss_mib']=max(report['sampled_peak_rss_mib'] or 0,value)
  save_report(folder,report)
 try:
  while time.monotonic()-start<duration:
   if (folder/'stop.request').exists():cancelled=True;break
   if hashes()!=frozen:raise ValueError('Código modificado.')
   from hashlib import sha256
   if sha256(Path(config['slm_config']).read_bytes()).hexdigest()!=config['config_sha256']:raise ValueError('Configuración SLM modificada.')
   # Límite lógico entre ciclos, no garantía física de disco durante una escritura.
   size=sum(p.stat().st_size for p in (root/'reports').rglob('*') if p.is_file())
   if size>300*1024*1024:raise ValueError('Presupuesto de reportes de 300 MiB excedido; no borrar evidencia.')
   lane=folder/f'cycle-{cycles:04d}';lane.mkdir(mode=0o700);began=time.monotonic()
   with (lane/'worker.log').open('x') as log:
    active=subprocess.Popen([sys.executable,str(root/'lab_cycle36d.py'),'--job',str(lane),'--config',config['slm_config']],stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    while active.poll() is None:
     heartbeat('cycle_running')
     if (folder/'stop.request').exists():cancelled=True;break
     if time.monotonic()-began>900:raise ValueError('Ciclo excedió 900 segundos.')
     time.sleep(2)
    if cancelled:break
   result=json.loads((lane/'cycle.json').read_text())
   if active.returncode!=0 or result.get('status')!='passed':raise ValueError('Ciclo falló; leer '+str(lane/'cycle.json'))
   active=None;cycles+=1;heartbeat('cycle_completed')
   while time.monotonic()-start<duration and time.monotonic()-began<config['interval']:
    if (folder/'stop.request').exists():cancelled=True;break
    heartbeat('idle_between_cycles');time.sleep(2)
   if cancelled:break
 except Exception as exc:errors.append(type(exc).__name__+': '+str(exc)[:700])
 finally:
  if active is not None and active.poll() is None:
   try:stop_owned(active)
   except Exception as exc:errors.append('Limpieza: '+str(exc)[:300])
  if hashes()!=frozen:errors.append('Código cambió al finalizar.')
  report.update(status=classification(time.monotonic()-start,cycles,errors,gaps,cancelled),cycles_completed=cycles,observation_gaps=gaps,elapsed_monotonic_seconds=round(time.monotonic()-start,3),heartbeat_unix=time.time())
  report['forty_eight_hours_completed']=report['status']=='completed_48h_scheduled_scope'
  report['limitation']='Ciclos de motores,Firefox local y latido del servicio con pausas; no carga continua/simultánea de todos los componentes, caída del ejecutor real, auditoría externa o certificación. RSS muestreado del árbol propio, no todo el servicio/host. Sin temperatura validada. No descarta fugas. Límite de reportes comprobado entre ciclos.'
  save_report(folder,report)
 return report


def pilot_valid(report, source_hashes, config_hash):
 # La evidencia local no está firmada; esta puerta evita saltarse el piloto por accidente.
 return (report.get('status')=='short_scheduled_scope_completed'
         and report.get('requested_seconds',0)>=300
         and report.get('cycles_completed',0)>=2
         and report.get('source_sha256')==source_hashes
         and report.get('config_sha256')==config_hash
         and not report.get('errors') and report.get('observation_gaps')==0)

def save_report(folder,report):
    text=json.dumps(report,ensure_ascii=False,indent=2)
    # Reemplazar solo los propios informes temporales; no tocar archivos del usuario.
    for name,content in [('report.json',text),('report.html','<meta charset="utf-8"><h1>IMMUNE · Paso 36D · Ciclos programados</h1>'
        '<p>Piloto y ciclos periódicos; alcance parcial.</p><pre>'+html.escape(text)+'</pre>')]:
        temp=folder/(name+'.tmp')
        fd=os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_TRUNC|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'w',encoding='utf-8') as out:out.write(content)
        os.replace(temp,folder/name)

