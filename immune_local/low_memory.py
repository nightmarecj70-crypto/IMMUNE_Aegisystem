"""Carga benigna AST/SQLite/lector del panel bajo presupuestos virtuales."""
import hashlib
import json
from pathlib import Path
import resource
import sys
import time
from .batch_analysis import analyze_batch
from .batch_stress import create_repository, check_run
from .batch_memory import memory_snapshot
from .local_panel import snapshot
from .sqlite_lab import measure
from .runtime import bounded_run

PROFILES=(2048,4096)


def parse_meminfo(text):
    values={}
    for line in text.splitlines():
        key,sep,rest=line.partition(':')
        if key in ('MemTotal','MemAvailable','SwapTotal','SwapFree') and sep:
            parts=rest.split()
            if len(parts)!=2 or parts[1]!='kB' or int(parts[0])<0:raise ValueError('Memoria/unidad inválida.')
            values[key]=int(parts[0])
    if set(values)!= {'MemTotal','MemAvailable','SwapTotal','SwapFree'} or values['MemTotal']==0:
        raise ValueError('meminfo incompleto.')
    if values['SwapFree']>values['SwapTotal'] or values['MemAvailable']>values['MemTotal']:
        raise ValueError('Contadores incoherentes.')
    return {key+'_mib':round(value/1024,3) for key,value in values.items()}


def guest_memory():
    if sys.platform!='linux':raise ValueError('Se requiere Linux.')
    return parse_meminfo(Path('/proc/meminfo').read_text()[:65536])


def vm_size_matches(info, expected):
    if expected not in PROFILES:raise ValueError('Perfil VM: 2048 o 4096 MiB.')
    # Margen por memoria reservada por el kernel; no autentica ajustes de Hyper-V.
    return .75*expected <= info['MemTotal_mib'] <= 1.05*expected


def worker(folder):
    config=json.loads((folder/'config.json').read_text())
    budget=config['budget_mib']
    if budget not in PROFILES:raise ValueError('Presupuesto no admitido.')
    start=time.monotonic();cpu=resource.getrusage(resource.RUSAGE_SELF)
    measurements=[dict(phase='startup',**memory_snapshot())]
    paths=[folder/'source'/('module_%02d.py'%i) for i in range(4)]
    runs=[]
    for index in range(3):
        trace=folder/('windows_%d.jsonl'%index)
        with trace.open('x') as output:
            summary=analyze_batch(paths,output,max_chunks=500,pause_seconds=.001,max_output_bytes=1048576)
        runs.append({'accounting_valid':check_run(summary,trace,4),'status':summary['status'],
                     'chunks':summary['chunks'],'coverage_complete':False})
    measurements.append(dict(phase='after_ast',**memory_snapshot()))
    sqlite_report=measure(folder/'sqlite')
    measurements.append(dict(phase='after_sqlite',**memory_snapshot()))
    view=folder/'panel';view.mkdir(mode=0o700)
    (view/'report.json').write_text(json.dumps(sqlite_report))
    panel=snapshot(view)
    measurements.append(dict(phase='after_panel_reader',**memory_snapshot()))
    after=resource.getrusage(resource.RUSAGE_SELF)
    result={'budget_mib':budget,'runs':runs,'measurements':measurements,
            'sqlite_checks_passed':sqlite_report['checks_passed'],
            'panel_reports_read':len(panel['reports']),'panel_read_errors':panel['read_errors'],
            'elapsed_seconds':round(time.monotonic()-start,4),
            'cpu_seconds':round(after.ru_utime+after.ru_stime-cpu.ru_utime-cpu.ru_stime,4)}
    print(json.dumps(result))
    return 0


def valid_result(result,budget):
    if not isinstance(result,dict) or result.get('budget_mib')!=budget:return False
    if result.get('sqlite_checks_passed') is not True or result.get('panel_reports_read')!=1 or result.get('panel_read_errors')!=0:return False
    runs=result.get('runs');readings=result.get('measurements')
    if not isinstance(runs,list) or len(runs)!=3:return False
    if any(not isinstance(r,dict) or r.get('accounting_valid') is not True or r.get('status')!='completed' or type(r.get('chunks')) is not int or r['chunks']<=0 for r in runs):return False
    phases=('startup','after_ast','after_sqlite','after_panel_reader');previous=0
    if not isinstance(readings,list) or len(readings)!=len(phases):return False
    for reading,phase in zip(readings,phases):
        if not isinstance(reading,dict) or reading.get('phase')!=phase:return False
        rss=reading.get('process_lifetime_peak_rss_kib')
        if type(rss) is not int or rss<=0 or rss<previous:return False
        previous=rss
        if reading.get('process_lifetime_peak_rss_mib')!=round(rss/1024,4):return False
        if any(reading.get(key)!=budget*1048576 for key in ('address_space_soft_bytes','address_space_hard_bytes')):return False
    return True


def evaluate(folder,script,expected_vm=None,runner=bounded_run):
    before=guest_memory()
    report={'stage':'master_step_24_low_memory','status':'incomplete','guest_before':before,
            'profiles':[],'samples_executed':False,'slm_run':False,'clamav_run':False,
            'active_rules_changed':False,'zero_day_confirmed':False,'temperature_measured':False,
            'full_stack_validated':False,'vm_hypervisor_settings_authenticated':False,
            'scope':'synthetic_ast_sqlite_panel_reader_only',
            'expected_vm_mib':expected_vm,
            'limitation':'RLIMIT_AS limita espacio virtual por proceso, no RAM total. RSS pico de vida del '
                'auxiliar, no todo el sistema. MemTotal es memoria visible al Linux invitado; no autentica '
                'configuración del host. Swap puede intervenir. Sin SLM, ClamAV, servidor web activo, '
                'navegación, temperatura ni estabilidad de 48 horas.'}
    if expected_vm is not None and not vm_size_matches(before,expected_vm):
        report['status']='vm_size_mismatch';return report
    for budget in PROFILES:
        private=folder/('budget_%d'%budget);private.mkdir(mode=0o700)
        paths,manifest=create_repository(private/'source',4,131072)
        (private/'config.json').write_text(json.dumps({'budget_mib':budget}))
        result={'budget_mib':budget,'status':'incomplete','source_bytes':524288}
        try:
            code,output=runner([sys.executable,str(script),'_worker','--job',str(private)],
                               timeout=90,memory_mb=budget,output_limit=32768)
            result['worker_exit_code']=code
            payload=json.loads(output)
            result['measurements_valid']=valid_result(payload,budget)
            result['source_unchanged']=all(hashlib.sha256(p.read_bytes()).hexdigest()==m['sha256'] for p,m in zip(paths,manifest))
            result['result']=payload
            if code==0 and result['measurements_valid'] and result['source_unchanged']:result['status']='completed'
        except (OSError,ValueError,TypeError,TimeoutError) as error:result['reason']=str(error)[:500]
        report['profiles'].append(result)
    report['guest_after']=guest_memory()
    matched=expected_vm is None or vm_size_matches(report['guest_after'],expected_vm)
    report['visible_vm_size_matches_requested']=None if expected_vm is None else matched
    if matched and all(r['status']=='completed' for r in report['profiles']):
        report['status']='vm_size_observed_and_workload_completed' if expected_vm else 'process_profiles_completed'
    return report
