"""Carga AST fija con ritmo acotado y supervisor; sin SLM ni ejecución de muestras."""
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import resource
import selectors
import signal
import subprocess
import sys
import time
from .code_structure_current import analyze_structure,ANALYZER_VERSION
from .coverage_eval import validate_cases
from .transfer_audit import DATASET_SHA256
from .resource_monitor import process_sample,temperature_sample,cpu_interval,summarize,SOURCES

ROOT=Path(__file__).resolve().parents[1]
LIMITATION=('Medición local del auxiliar AST y su monitor con un lote fijo y ritmo limitado. '
            'No mide navegación, ClamAV, SLM, consumo eléctrico, temperatura del host Windows ni '
            'estabilidad de 48 horas. No garantiza ausencia de sobrecalentamiento o fugas.')


def validate_parameters(duration,idle,interval,rate):
    for value,minimum,maximum,name in ((duration,1,300,'duration'),(idle,.3,10,'idle'),
                                     (interval,.05,5,'interval'),(rate,1,100,'rate')):
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or not minimum<=value<=maximum:
            raise ValueError(name+' fuera del rango permitido')


def fixed_dataset():
    raw=(ROOT/'examples/transfer_cases_v1.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=DATASET_SHA256:raise ValueError('Lote fijo modificado')
    return validate_cases(json.loads(raw))


def worker(duration,idle,rate):
    # Límites solo en este auxiliar: el monitor conserva capacidad de escribir evidencia.
    os.nice(10)
    resource.setrlimit(resource.RLIMIT_AS,(384*1024*1024,)*2)
    resource.setrlimit(resource.RLIMIT_CPU,(math.ceil(duration+idle+5),)*2)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    dataset=fixed_dataset()
    start=time.monotonic()
    visible_stat=Path('/proc/self/stat').read_text()
    own_identity=process_sample('self')
    print(json.dumps({'ready':True,'start':start,'pid':os.getpid(),
                      'proc_pid':int(visible_stat.split()[0]),
                      'start_ticks':own_identity['start_ticks']}),flush=True)
    time.sleep(idle)
    load_start=time.monotonic();end=load_start+duration
    passes=0;cases=0;signals=0;overruns=0
    while time.monotonic()<end:
        pass_start=time.monotonic()
        for case in dataset['cases']:
            if time.monotonic()>=end:break
            result=analyze_structure(case['code'])
            cases+=1;signals+=bool(result['operations'])
        passes+=1
        remaining=1/rate-(time.monotonic()-pass_start)
        if remaining>0:time.sleep(min(remaining,max(0,end-time.monotonic())))
        else:overruns+=1  # No recuperar retrasos ejecutando ráfagas adicionales.
    print(json.dumps({'completed':True,'passes_started':passes,'cases_analyzed':cases,
                      'signals_observed':signals,'pacing_overruns':overruns,
                      'load_elapsed_seconds':round(time.monotonic()-load_start,4),
                      'cases_per_second_observed':round(cases/(time.monotonic()-load_start),4),
                      'samples_executed':False,'slm_run':False}),flush=True)


def stop_worker(process):
    # Grupo creado exclusivamente para este auxiliar; nunca usar PID de un usuario.
    if process.poll() is None:
        try:os.killpg(process.pid,signal.SIGKILL)
        except ProcessLookupError:pass
    process.wait(timeout=5)


def run_lab(duration=30,idle=3,interval=.5,rate=25,temperature_reader=temperature_sample):
    validate_parameters(duration,idle,interval,rate)
    fixed_dataset()  # Fallar antes de crear procesos si cambia el conjunto.
    argv=[sys.executable,str(ROOT/'lab_resource_usage.py'),'--worker',
          '--duration',str(duration),'--idle',str(idle),'--rate',str(rate)]
    samples=[];errors=[];result=None;status='incomplete';process=None
    started_at=datetime.now(timezone.utc).isoformat()
    started=time.monotonic()
    try:
        process=subprocess.Popen(argv,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE,start_new_session=True,text=True,
                                 cwd=ROOT,env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8'})
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout,selectors.EVENT_READ)
            if not selector.select(5):raise TimeoutError('Auxiliar sin confirmación de inicio')
        ready_line=process.stdout.readline(1024)
        ready=json.loads(ready_line)
        if ready.get('ready') is not True or ready.get('pid')!=process.pid:
            raise ValueError('Confirmación de inicio inválida')
        proc_pid=ready.get('proc_pid')
        if type(proc_pid) is not int or proc_pid<=0 or type(ready.get('start_ticks')) is not int:
            raise ValueError('Identidad /proc inválida')
        start=ready['start'];deadline=start+idle+duration+5
        previous=None;identity=ready['start_ticks']
        while process.poll() is None:
            now=time.monotonic()
            if now>=deadline:raise TimeoutError('Tiempo máximo del laboratorio agotado')
            try:
                own=process_sample('self');child=process_sample(proc_pid)
                if child['start_ticks']!=identity:raise ValueError('PID del auxiliar reutilizado')
            except (OSError,ValueError) as exc:
                if process.poll() is not None:break
                
                if len(errors)<64:errors.append('Muestra de proceso no disponible: '+str(exc))
                previous=None
                time.sleep(interval);continue
            now=time.monotonic()
            row={'elapsed_seconds':round(now-start,6),'phase':'idle' if now-start<idle else 'load',
                 'worker':child,'monitor':own,'temperature':temperature_reader(),
                 'interval_seconds':None,'worker_cpu_percent':None,'monitor_cpu_percent':None}
            if previous and previous['phase']==row['phase']:
                elapsed=row['elapsed_seconds']-previous['elapsed_seconds']
                row['interval_seconds']=elapsed
                row['worker_cpu_percent']=cpu_interval(previous['worker'],child,elapsed)
                row['monitor_cpu_percent']=cpu_interval(previous['monitor'],own,elapsed)
            samples.append(row);previous=row
            time.sleep(min(interval,max(0,deadline-time.monotonic())))
        out=process.stdout.read(8193);err=process.stderr.read(4097)
        if len(out)>8192 or len(err)>4096:raise ValueError('Salida de auxiliar fuera de límite')
        if process.returncode!=0:raise RuntimeError('Auxiliar terminó con código '+str(process.returncode)+': '+err[:500])
        result=json.loads(out)
        if result.get('completed') is not True:raise ValueError('Auxiliar no completó el trabajo')
        status='completed'
    except KeyboardInterrupt:
        status='cancelled';errors.append('Cancelado por el usuario; evidencia parcial.')
    except (OSError,ValueError,RuntimeError,TimeoutError) as exc:
        errors.append(str(exc))
    finally:
        if process is not None:
            stop_worker(process)
            process.stdout.close();process.stderr.close()
    summary=summarize(samples)
    if status=='completed' and any(summary[p]['worker_cpu_percent_one_core']['samples']==0 for p in ('idle','load')):
        status='incomplete';errors.append('Faltan intervalos CPU válidos en alguna fase.')
    temperatures=[r['temperature'] for r in samples]
    available=sum(t['status']=='available' for t in temperatures)
    return {'stage':'master_step_04_local_resource_measurement','status':status,
            'started_at':started_at,'measurement_completed':status=='completed','elapsed_seconds':round(time.monotonic()-started,4),
            'environment':{'python':platform.python_version(),'system':platform.system(),
                           'kernel':platform.release(),'logical_cpu_count':os.cpu_count(),
                           'ticks_per_second':os.sysconf('SC_CLK_TCK'),
                           'proc_pid_namespace_differs':int(Path('/proc/self/stat').read_text().split()[0])!=os.getpid()},
            'configuration':{'load_seconds':duration,'idle_seconds':idle,'sample_interval_seconds':interval,
                             'target_passes_per_second':rate,'cases_per_pass':24,
                             'worker_virtual_memory_limit_mib':384,'worker_nice_increment':10,
                             'max_load_seconds':300},
            'summary':summary,'worker_result':result,'errors':errors,'samples':samples,
            'temperature':{'status':'available' if available else 'unavailable',
                           'samples_with_readings':available,'total_samples':len(samples),
                           'scope':'Sensors exposed to measured Linux, not verified host CPU temperature',
                           'host_temperature_measured':False},
            'analyzer_version':ANALYZER_VERSION,'dataset_sha256':DATASET_SHA256,
            'analyzer_sha256':hashlib.sha256((ROOT/'immune_local/code_structure_current.py').read_bytes()).hexdigest(),
            'samples_executed':False,'slm_run':False,'active_rules_changed':False,
            'thermal_safety_certified':False,'resource_budget_certified':False,
            'limitation':LIMITATION,'metric_sources':SOURCES}
