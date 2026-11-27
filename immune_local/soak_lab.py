"""Ensayo prolongado propio: carga ficticia y evidencias acotadas, sin motores externos."""
from collections import deque
from datetime import datetime, timezone
import hashlib
import html
import json
import math
import os
from pathlib import Path
import resource
import statistics
import time
from .storage import Store, read_bounded
from .result_cache import ResultCache,review_cached
from .local_panel import snapshot
from .resource_monitor import process_sample
from .runtime import harden

MAX_DURATION=172800
MAX_LOG_BYTES=16*1024*1024
LIMITATION=('Carga sintética de revisión AST, filtros, SQLite, caché LRU y lector del panel en un '
    'auxiliar. No ejecuta muestras, SLM, ClamAV, navegación ni servidor web. RSS muestreado, no '
    'prueba exhaustiva de fugas. Un resultado corto no valida 48 horas. Informes locales sin '
    'autoría autenticada; no garantiza protección, temperatura ni todo IMMUNE estable.')


def validate_config(config):
    if not isinstance(config,dict) or set(config)!={'duration_seconds','interval_seconds','sample_seconds'}:
        raise ValueError('Configuración incompleta.')
    for key,low,high in (('duration_seconds',1,MAX_DURATION),('interval_seconds',.1,60),('sample_seconds',1,60)):
        value=config[key]
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or not low<=value<=high:
            raise ValueError(key+' fuera del rango.')
    if math.ceil(config['duration_seconds']/config['sample_seconds'])+1>6000:
        raise ValueError('Intervalo de muestreo demasiado pequeño para la duración.')
    return config


def read_json(path):return json.loads(read_bounded(path))


def save_report(folder,report):
    text=json.dumps(report,ensure_ascii=False,indent=2)
    # Reemplazar solo los propios informes temporales; no tocar archivos del usuario.
    for name,content in [('report.json',text),('report.html','<meta charset="utf-8"><h1>IMMUNE · Paso 26 · Estabilidad</h1>'
        '<p>Una prueba corta no valida 48 horas. Alcance parcial.</p><pre>'+html.escape(text)+'</pre>')]:
        temp=folder/(name+'.tmp')
        fd=os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_TRUNC|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'w',encoding='utf-8') as out:out.write(content)
        os.replace(temp,folder/name)


def growth_assessment(first,last,total_samples=0):
    if total_samples<120 or len(first)<60 or len(last)<60:
        return {'status':'insufficient_samples','growth_mib':None,'leak_confirmed':False}
    delta=statistics.median(last)-statistics.median(first)
    return {'status':'review_growth' if delta>16 else 'no_threshold_alert',
            'growth_mib':round(delta,4),'threshold_mib':16,'leak_confirmed':False}


class Workload:
    def __init__(self,folder):
        self.store=Store(folder/'state')
        self.cache=ResultCache(self.store,max_rows=32)
        self.folder=folder;self.cycles=0;self.hits=0;self.misses=0
    def cycle(self):
        # eval es texto para revisión: jamás se ejecuta el contenido de la muestra.
        index=self.cycles%64
        data=('def compute(user_input):\n    return eval(user_input)\n# case '+str(index)
              if index%4==0 else 'def add(a,b):\n    return a+b\n# case '+str(index)).encode()
        report=review_cached(self.store,self.cache,data)
        if report['decision'] not in ('review','unknown','incomplete'):raise ValueError('Decisión inesperada.')
        if not report['cache_written'] and not report['cache_hit']:raise ValueError('Caché no disponible para la carga.')
        # Repetir consultas ya disponibles; no escribir recencia en cada acierto.
        for _ in range(3):
            if self.cache.get(report['sha256'],report['policy_sha256']) is None:raise ValueError('Acierto esperado ausente.')
        self.cycles+=1;self.hits+=3+int(report['cache_hit']);self.misses+=int(not report['cache_hit'])
        if self.cycles%12==0:
            view=snapshot(self.folder)
            if view['read_errors']:raise ValueError('Error de lectura del panel.')
    def stats(self):
        return {'cycles':self.cycles,'cache_hits':self.hits,'cache_misses':self.misses,
            'cache':self.cache.stats(),'audit_rows':self.store.db.execute('SELECT count(*) FROM events').fetchone()[0]}
    def close(self):
        saved=self.cache.close();self.store.close();return saved


def run_job(folder,config,workload_factory=Workload,monotonic=time.monotonic,wall=time.time,
            sleep=time.sleep,sampler=lambda:process_sample('self'),apply_limits=True):
    validate_config(config)
    if apply_limits:
        harden();os.nice(10)
        resource.setrlimit(resource.RLIMIT_AS,(512*1048576,)*2)
        resource.setrlimit(resource.RLIMIT_NOFILE,(128,128))
        resource.setrlimit(resource.RLIMIT_FSIZE,(MAX_LOG_BYTES,)*2)
    source_root=Path(__file__).parent
    sources=sorted(source_root.glob('*.py'))+[source_root.parent/'lab_soak.py']
    fingerprints={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
    start=monotonic();previous_mono=start;previous_wall=wall();work=None
    report={'stage':'master_step_26_soak','status':'running','requested_seconds':config['duration_seconds'],
        'started_at':datetime.now(timezone.utc).isoformat(),'heartbeat_unix':previous_wall,
        'source_sha256':fingerprints,
        'elapsed_monotonic_seconds':0,'samples':0,'observation_gaps':0,'errors':[],
        'samples_executed':False,'slm_run':False,'clamav_run':False,'active_rules_changed':False,
        'full_stack_validated':False,'forty_eight_hours_completed':False,'memory_leak_excluded':False,
        'temperature_measured':False,'limitation':LIMITATION,
        'requested_process_virtual_memory_mib':512,'worker_pid_informative':os.getpid()}
    first=[];last=deque(maxlen=60);trend_samples=0;next_cycle=start;next_sample=start
    warmup=min(600,config['duration_seconds']*.1)
    try:
        save_report(folder,report);work=workload_factory(folder)
        log_path=folder/'samples.jsonl'
        with log_path.open('x',encoding='utf-8') as log:
            while True:
                now=monotonic();current_wall=wall();elapsed=now-start
                if (abs(current_wall-previous_wall-(now-previous_mono))>30
                    or now-previous_mono>max(30,3*config['interval_seconds'])):
                    report['observation_gaps']+=1
                previous_wall=current_wall;previous_mono=now
                report['elapsed_monotonic_seconds']=round(elapsed,4)
                if (folder/'stop.request').exists():report['status']='cancelled';break
                if now>=next_cycle and elapsed<config['duration_seconds']:
                    work.cycle();next_cycle=monotonic()+config['interval_seconds']
                if now>=next_sample or elapsed>=config['duration_seconds']:
                    metric=sampler()
                    rss=metric['rss_mib']
                    if not isinstance(rss,(float,int)) or not math.isfinite(rss) or rss<=0:raise ValueError('RSS no disponible.')
                    row={'elapsed_seconds':round(elapsed,4),'rss_mib':rss,'hwm_mib':metric.get('hwm_mib'),
                         'cpu_seconds':metric['cpu_seconds'],'work':work.stats()}
                    raw=json.dumps(row,separators=(',',':'))+'\n'
                    if log.tell()+len(raw.encode())>MAX_LOG_BYTES:raise ValueError('Límite de evidencia alcanzado.')
                    log.write(raw);log.flush();report['samples']+=1
                    report['latest_sample']=row;report['heartbeat_unix']=current_wall
                    if elapsed>=warmup:
                        trend_samples+=1
                        if len(first)<60:first.append(rss)
                        last.append(rss)
                    if report['samples']>=6000:raise ValueError('Presupuesto de muestras agotado.')
                    if elapsed<config['duration_seconds']:save_report(folder,report)
                    next_sample=now+config['sample_seconds']
                if elapsed>=config['duration_seconds']:
                    report['status']='duration_completed';break
                sleep(min(1,max(.01,min(next_cycle,next_sample,start+config['duration_seconds'])-monotonic())))
    except KeyboardInterrupt:report['status']='cancelled'
    except Exception as error:
        report['status']='failed';report['errors'].append(type(error).__name__+': '+str(error)[:500])
    finally:
        if work is not None:
            try:
                report['work']=work.stats();report['recency_saved_at_close']=work.close()
                if not report['recency_saved_at_close']:
                    report['errors'].append('No se pudo guardar la recencia al cerrar.');report['status']='failed'
            except Exception as error:
                report['errors'].append('Cierre: '+str(error)[:500]);report['status']='failed'
        try:
            report['code_unchanged']=all(hashlib.sha256(p.read_bytes()).hexdigest()==fingerprints[p.name] for p in sources)
            if not report['code_unchanged']:
                report['errors'].append('Código modificado durante el ensayo.');report['status']='failed'
        except OSError as error:
            report['code_unchanged']=False;report['errors'].append(str(error)[:500]);report['status']='failed'
        report['elapsed_monotonic_seconds']=round(monotonic()-start,4)
        report['heartbeat_unix']=wall();report['growth']=growth_assessment(first,list(last),trend_samples)
        report['forty_eight_hours_completed']=(report['status']=='duration_completed'
            and config['duration_seconds']==MAX_DURATION and report['elapsed_monotonic_seconds']>=MAX_DURATION
            and report['observation_gaps']==0 and not report['errors'])
        if report['status']=='duration_completed':
            report['status']=('completed_with_observation_gaps' if report['observation_gaps'] else
                             'completed_with_growth_alert' if report['growth']['status']=='review_growth' else
                             'completed_48h_in_scope' if report['forty_eight_hours_completed'] else 'short_run_completed')
        save_report(folder,report)
    return report
