"""Carga integrada propia; distinguir ejecución, disponibilidad y aprobación."""
import hashlib,html,json,os,signal,subprocess,sys,time
from pathlib import Path
from .storage import Store,read_bounded
from .result_cache import ResultCache,review_cached
from .chunking import iter_chunks
from .code_structure_current import analyze_structure
from .filters import inspect
from .resource_monitor import process_sample,temperature_sample
from .clamav_validation import write_private

ROOT=Path(__file__).resolve().parents[1]
LIMITATION=('Carga sintética de AST por ventanas, HTML offline y caché, con motores optativos sobre '
 'muestras fijas benignas. No navegación/intercepción real, malware real, evaluación independiente '
 'ni prueba sostenida de toda la pila. RSS agregado puede duplicar páginas compartidas; muestreo '
 'puede omitir procesos breves. Sensores del invitado no autentican temperatura del host. '
 'No certifica protección, zero-days, ausencia de fugas ni aptitud comercial.')

def hashes():
    return {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(ROOT.rglob('*.py'))
      if not any(x in ('reports','venv','.venv','__pycache__') for x in p.relative_to(ROOT).parts)}

def validate_duration(value):
    if type(value) is not int or not 1<=value<=300:raise ValueError('Duración: 1–300 segundos.')
    return value

def static_work(folder,duration):
    validate_duration(duration);source=folder/'source.txt'
    # Texto fijo; nunca importar ni ejecutar el repositorio sintético.
    line=b'value = 1 + 2 # texto sintetico\n'
    raw=(line*((262144//len(line))+1))[:262144]
    write_private(source,raw.decode());original=hashlib.sha256(raw).hexdigest()
    store=Store(folder/'state');cache=ResultCache(store,max_rows=32)
    start=time.monotonic();runs=chunks=signals=partial=html_reviews=hits=0;closed=False
    try:
        while time.monotonic()-start<duration:
            for chunk in iter_chunks(source,window_bytes=8192,overlap_bytes=512,max_file_bytes=262144,max_chunks=100):
                structure=analyze_structure(chunk.text);chunks+=1;signals+=bool(structure['operations']);partial+=bool(structure['limitations'])
            for text in (b'<p>Documento ficticio</p>',b'<p>Tu cuenta ser\xc3\xa1 suspendida; env\xc3\xadame tu contrase\xc3\xb1a</p>'):
                inspect(text,'html','https://study.example.invalid');html_reviews+=1
            # Un fragmento repetido ejercita reutilización y auditoría local.
            for _ in range(3):
                r=review_cached(store,cache,b'def add(a,b):\n return a+b\n');hits+=bool(r.get('cache_hit'))
            runs+=1;time.sleep(.05)
        stats=cache.stats();closed=cache.close();store.close()
        if not closed:raise ValueError('No se guardó recencia al cerrar.')
        unchanged=hashlib.sha256(read_bounded(source)).hexdigest()==original
        if not unchanged:raise ValueError('Fuente sintética alterada.')
        return {'status':'passed','runs':runs,'chunks':chunks,'windows_with_signal':signals,
          'partial_windows':partial,'html_reviews':html_reviews,'cache_hits':hits,'cache':stats,
          'recency_saved_at_close':closed,'source_unchanged':unchanged,'samples_executed':False,
          'scope':'synthetic_256KiB_text_AST_offline_HTML_cache','semantic_coverage_complete':False}
    finally:
        if not closed:cache.close();store.close()

def component(kind,folder,duration,config=None):
    if kind=='static':return static_work(folder,duration)
    if kind=='clamav':
        from .clamav_validation import run_validation
        report,path=run_validation(folder)
        return {'status':'passed' if report['status']=='passed' else 'unavailable' if report['status']=='unavailable' else 'failed',
          'engine_status':report['status'],'detail_report':str(path/'report.json'),'samples_executed':False}
    if kind=='sandbox':
        from lab_authorized_sandbox import FIXTURES
        from .authorized_sandbox import read_snapshot
        from .sandbox_trace import execute_traced,fixture_event_check
        cases=[]
        for name,text in FIXTURES.items():
            path=folder/(name+'.py');write_private(path,text);_,digest=read_snapshot(path)
            result=execute_traced(path,digest,True,retain_inconclusive_to=folder/('inconclusive_'+name+'.trace'))
            cases.append({'case':name,'passed':fixture_event_check(name,result),'result':result})
        status='passed' if all(x['passed'] for x in cases) else 'unavailable' if any(x['result']['status']=='unavailable' for x in cases) else 'failed'
        return {'status':status,'cases':cases,'scope':'four_known_benign_copies_selected_syscalls',
          'benign_copy_execution_attempted':True,'originals_executed':False}
    if kind=='slm':
        if config is None:return {'status':'unavailable','reason':'No se indicó configuración local; no hubo inferencia.'}
        from .slm import analyze,load_config
        options=load_config(config)
        if options['threads']>2 or options['memory_mb']>4096:raise ValueError('Para esta carga usa un perfil CPU de hasta 2 hilos y 4096 MiB virtuales.')
        result=analyze('def compute(user_input):\n return eval(user_input)\n',config)
        return {'status':'passed' if result.get('status')=='candidate' and result.get('response_format_valid') is True else 'unavailable' if result.get('status')=='unavailable' else 'failed',
          'result':result,'quality_validated':False,'samples_executed':False}
    raise ValueError('Componente desconocido.')

def classify(results):
    # Ningún ausente, no solicitado o fallo se convierte en aprobación.
    statuses=[r.get('status') for r in results.values()]
    if any(s in ('failed','error','timeout','interrupted') for s in statuses):return 'failed'
    return 'completed_requested_fixtures' if set(results)=={'static','clamav','sandbox','slm'} and all(s=='passed' for s in statuses) else 'partial'

def descendants(pid,limit=128):
    # Solo consultar la jerarquía de auxiliares que acabamos de crear.
    pending=[pid];seen=set()
    while pending:
        current=pending.pop()
        if current in seen:continue
        if len(seen)>=limit:raise ValueError('Demasiados descendientes para monitorizar.')
        seen.add(current)
        try:
            pending.extend(int(x) for x in Path(f'/proc/{current}/task/{current}/children').read_text().split())
        except FileNotFoundError:pass
    return seen

def sample_owned(active,ledger):
    rss=[];errors=0;count=0;enumeration_errors=0
    for process in active:
        try:owned=descendants(process.pid)
        except (OSError,ValueError):
            enumeration_errors+=1;owned={process.pid}
        for pid in owned:
            try:
                data=process_sample(pid);key=(pid,data['start_ticks'])
                ledger[key]=max(ledger.get(key,0),data['cpu_seconds']);rss.append(data['rss_mib']);count+=1
            except (OSError,ValueError):errors+=1
    return {'rss_sum_mib':round(sum(rss),4) if rss else None,'processes_observed':count,
      'read_errors':errors,'descendant_enumeration_errors':enumeration_errors,
      'cpu_seconds_observed_lower_bound':round(sum(ledger.values()),4) if ledger else None}

def stop_owned(process):
    # Cancelar solo auxiliares y descendientes propios cuya identidad se verificó.
    identities={}
    try:owned=descendants(process.pid)
    except (OSError,ValueError):owned={process.pid}
    for pid in owned:
        try:identities[pid]=process_sample(pid)['start_ticks']
        except (OSError,ValueError):pass
    for pid,start in sorted(identities.items(),key=lambda x:x[0]==process.pid):
        try:
            if process_sample(pid)['start_ticks']==start:os.kill(pid,signal.SIGKILL)
        except (OSError,ValueError):pass
    if process.poll() is None:process.kill()
    process.wait(timeout=5)

def supervise(folder,script,duration=60,config=None,run_engines=True):
    validate_duration(duration);before=hashes();results={};queue=['clamav','sandbox','slm'] if run_engines else []
    if not run_engines:
        results.update({k:{'status':'not_requested'} for k in ('clamav','sandbox','slm')})
    active={};streams={};ledger={};samples=[];overlap=False;start=time.monotonic();cancelled=False
    def launch(kind):
        lane=folder/kind;lane.mkdir(mode=0o700)
        stream=(lane/'worker.log').open('x');streams[kind]=stream
        argv=[sys.executable,str(script),'_worker','--component',kind,'--job',str(lane),'--duration',str(duration)]
        if config is not None:argv+=['--config',str(Path(config).resolve())]
        process=subprocess.Popen(argv,stdin=subprocess.DEVNULL,stdout=stream,stderr=subprocess.STDOUT,start_new_session=True)
        active[kind]=(process,time.monotonic(),duration+30 if kind=='static' else 390 if kind=='slm' else 180)
    try:
        launch('static')
        if queue:launch(queue.pop(0))
        next_sample=0
        while active:
            now=time.monotonic()
            if now>=next_sample:
                live={k:v for k,v in active.items() if v[0].poll() is None}
                metric=sample_owned([x[0] for x in live.values()],ledger);metric['elapsed_seconds']=round(now-start,3)
                metric['active_workers']=sorted(live);samples.append(metric);overlap|=len(live)>1;next_sample=now+1
                if len(samples)>1000:raise ValueError('Límite de muestras alcanzado.')
            for kind,(process,began,timeout) in list(active.items()):
                if process.poll() is None and now-began>timeout:
                    stop_owned(process);results[kind]={'status':'timeout'}
                elif process.poll() is not None:
                    try:
                        result=json.loads(read_bounded(folder/kind/'result.json'))
                        if not isinstance(result,dict) or result.get('status') not in ('passed','failed','unavailable','error'):raise ValueError('Resultado no admitido.')
                        if process.returncode!=0 and result['status']=='passed':raise ValueError('Salida fallida con resultado aprobado.')
                        results[kind]=result
                    except (OSError,ValueError):results[kind]={'status':'error','reason':'Falta resultado válido; revisar worker.log.'}
                else:continue
                streams[kind].close();del active[kind]
                if kind!='static' and queue:launch(queue.pop(0))
            time.sleep(.1)
    except KeyboardInterrupt:cancelled=True
    except Exception as error:
        results['supervisor']={'status':'error','reason':str(error)[:500]}
    finally:
        for kind,(process,_,_) in active.items():
            if process.poll() is None:
                try:stop_owned(process)
                except (OSError,ValueError,subprocess.TimeoutExpired) as error:
                    results['cleanup_'+kind]={'status':'error','reason':str(error)[:500]}
            streams[kind].close();results[kind]={'status':'interrupted'}
        for kind in queue:results[kind]={'status':'not_run'}
    unchanged=hashes()==before
    if not unchanged:results['source']={'status':'error','reason':'Código cambiado durante ensayo.'}
    status='cancelled' if cancelled else classify(results)
    rss=[r['rss_sum_mib'] for r in samples if r['rss_sum_mib'] is not None]
    temp=temperature_sample()
    report={'stage':'master_step_29_integrated_benign_load','status':status,'components':results,
      'duration_static_requested_seconds':duration,'elapsed_seconds':round(time.monotonic()-start,3),
      'code_unchanged':unchanged,'source_sha256':before,'monitor_samples':len(samples),'samples':samples,
      'sampled_process_tree_peak_rss_mib':max(rss) if rss else None,
      'cpu_seconds_observed_lower_bound':round(sum(ledger.values()),4) if ledger else None,'overlap_observed':overlap,
      'resource_measurement_status':'unavailable' if not rss else 'partial' if any(r['descendant_enumeration_errors'] or r['read_errors'] for r in samples) else 'sampled',
      'resource_scope':'sampled_owned_worker_descendants_excludes_host_and_monitor_RSS_shared_pages_may_repeat',
      'temperature':temp,'temperature_scope':'one_final_read_of_guest_exposed_sensors_not_host_verified',
      'full_stack_validated':False,'real_navigation_tested':False,'real_malware_used':False,
      'benign_copies_may_have_executed':run_engines,'active_rules_changed':False,'trust_auto_added':False,
      'zero_day_confirmed':False,'protection_certified':False,'limitation':LIMITATION}
    write_private(folder/'report.json',json.dumps(report,ensure_ascii=False,indent=2))
    write_private(folder/'report.html','<!doctype html><meta charset="utf-8"><title>IMMUNE Paso 29</title><h1>IMMUNE · Carga integrada benigna</h1><p>'+html.escape(LIMITATION)+'</p><pre style="white-space:pre-wrap">'+html.escape(json.dumps(report,ensure_ascii=False,indent=2))+'</pre>')
    return report
