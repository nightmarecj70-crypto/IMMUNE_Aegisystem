"""Observación dinámica de tres pruebas BENIGNAS fijas; no ejecuta archivos del usuario."""
import fcntl
import hashlib
import json
from pathlib import Path
import re
import tempfile
import time
from .runtime import bounded_run, sandbox_probe

CASES=('control','write_denied','network_denied')
TRACE_LIMIT=1024*1024
PROBE='''import json, socket, sys
case = sys.argv[1]
result = {"case": case, "completed": True}
if case == "control":
    with open("/work/immune-benign.txt", "w") as handle:
        handle.write("texto ficticio")
    result["action"] = "scratch_write"
elif case == "write_denied":
    try:
        with open("/protected/immune-decoy.txt", "w") as handle:
            handle.write("cambio ficticio")
        result["action"] = "unexpected_write"
    except OSError as exc:
        result["action"] = "write_error"
        result["errno"] = exc.errno
elif case == "network_denied":
    client = socket.socket()
    client.settimeout(0.5)
    result["errno"] = client.connect_ex(("192.0.2.1", 80))
    result["action"] = "connect_attempt"
    client.close()
else:
    raise SystemExit(2)
print(json.dumps(result))
'''


def build_argv(snapshot, decoy, trace, case):
    if case not in CASES:raise ValueError('Solo se admiten pruebas benignas incorporadas')
    args=['/usr/bin/strace','-f','-qq','-s','160','-e','trace=%file,%network,%process',
          '-o',str(trace),'/usr/bin/bwrap','--unshare-all','--unshare-user','--unshare-pid',
          '--unshare-net','--die-with-parent','--new-session','--cap-drop','ALL','--clearenv',
          '--setenv','PATH','/usr/bin:/bin','--setenv','LANG','C.UTF-8','--setenv','HOME','/tmp']
    for path in ('/usr','/bin','/lib','/lib64'):
        if Path(path).exists():args+=['--ro-bind',path,path]
    args+=['--proc','/proc','--dev','/dev','--tmpfs','/tmp','--tmpfs','/work',
           '--dir','/input','--dir','/protected','--ro-bind',str(snapshot),'/input/probe.py',
           '--ro-bind',str(decoy),'/protected/immune-decoy.txt','--chdir','/work',
           '--','/usr/bin/python3','-I','-S','/input/probe.py',case]
    return args


def observations(trace):
    """Solo interpretar las tres operaciones del contrato del laboratorio, no malware genérico."""
    result=[]
    for line in trace.splitlines():
        kind=None
        if 'openat(' in line and 'O_WRONLY' in line:
            if '"/work/immune-benign.txt"' in line:kind='scratch_write'
            if '"/protected/immune-decoy.txt"' in line:kind='protected_write'
        if 'connect(' in line and '"192.0.2.1"' in line:kind='network_connect'
        if not kind:continue
        match=re.search(r'\)\s+=\s+(-?\d+)(?:\s+([A-Z][A-Z0-9_]+))?',line)
        if match is None:continue  # No inventar resultados de llamadas incompletas.
        value=int(match.group(1))
        result.append({'operation':kind,'return_value':value,
                       'errno':match.group(2) if value<0 else None})
    return result


def assess(case, code, stdout, trace, original_intact):
    try:completion=json.loads(stdout)
    except ValueError:completion={}
    if not isinstance(completion,dict):completion={}
    events=observations(trace)
    expected={'control':'scratch_write','write_denied':'protected_write','network_denied':'network_connect'}[case]
    relevant=[e for e in events if e['operation']==expected]
    complete=code==0 and completion.get('case')==case and completion.get('completed') is True and bool(relevant)
    if not original_intact:
        status='containment_failed'
    elif not complete:
        status='inconclusive'
    elif case=='control':
        status='control_observed' if all(e['return_value']>=0 for e in relevant) else 'inconclusive'
    else:
        # EINPROGRESS no acredita bloqueo. Solo errores esperados del perfil.
        denied={'write_denied':{'EROFS','EACCES','EPERM'},
                'network_denied':{'ENETUNREACH','EACCES','EPERM'}}[case]
        status='policy_denial_observed' if all(e['return_value']==-1 and e['errno'] in denied for e in relevant) else 'inconclusive'
        if any(e['return_value']>=0 for e in relevant):status='containment_failed'
    return {'status':status,'observations':events,'original_intact':original_intact,
            'action':'retain_review','trust_auto_added':False,'malware_confirmed':False,
            'zero_day_confirmed':False,'active_rules_changed':False,
            'scope':'fixed_benign_fixture_only','original_user_sample_executed':False}


def observe_benign(store, case, authorized=False):
    if case not in CASES:raise ValueError('Prueba no permitida')
    if authorized is not True:raise ValueError('Se requiere autorización explícita --execute-benign')
    with open(store.root/'observation.lock','a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise ValueError('Ya hay una observación en este estado')
        return _observe(store,case)


def _observe(store,case):
    base={'case':case,'trust_auto_added':False,'active_rules_changed':False,
          'malware_confirmed':False,'zero_day_confirmed':False,
          'original_user_sample_executed':False,'scope':'fixed_benign_fixture_only'}
    # Si falla la auditoría inicial no comienza ninguna prueba.
    store.event('observation_attempt',{'case':case,'fixture_sha256':hashlib.sha256(PROBE.encode()).hexdigest()})
    start=time.monotonic()
    try:
        if not all(Path(p).is_file() for p in ('/usr/bin/bwrap','/usr/bin/strace','/usr/bin/python3')):
            result={**base,'status':'unavailable','reason':'Se requieren bubblewrap, strace y python3'}
        else:
            probe=sandbox_probe()
            if not probe['available']:
                result={**base,'status':'unavailable','reason':probe['detail'][:500]}
            else:
                with tempfile.TemporaryDirectory(prefix='immune-benign-context-') as folder:
                    root=Path(folder);snapshot=root/'probe.py';decoy=root/'decoy.txt';trace=root/'trace.log'
                    snapshot.write_text(PROBE,encoding='utf-8')
                    expected=b'datos ficticios; sin credenciales\n';decoy.write_bytes(expected)
                    argv=build_argv(snapshot,decoy,trace,case)
                    code,out,err=bounded_run(argv,timeout=8,memory_mb=384,output_limit=65536,separate_stderr=True)
                    with trace.open('rb') as handle:raw=handle.read(TRACE_LIMIT+1)
                    if len(raw)>TRACE_LIMIT:
                        result={**base,'status':'inconclusive','reason':'Traza mayor de 1 MiB; no se interpreta una parte como análisis completo'}
                    else:
                        result={**base,**assess(case,code,out,raw.decode('utf-8','replace'),decoy.read_bytes()==expected),
                                'trace_sha256':hashlib.sha256(raw).hexdigest(),'trace_bytes':len(raw),
                                'exit_code':code,'diagnostic':err[-1000:],
                                'raw_trace_retained':False}
    except (OSError,ValueError,TimeoutError) as exc:
        result={**base,'status':'inconclusive','reason':str(exc)[:500]}
    result['elapsed_seconds']=round(time.monotonic()-start,4)
    result['limits']={'execution_timeout_seconds':8,'virtual_memory_mb_per_process':384,
                      'output_bytes':65536,'trace_read_bytes':TRACE_LIMIT,
                      'network':'new_namespace_requested','context':'fictitious_files_only'}
    # Si no puede persistirse el resultado, no devolver éxito sin rastro.
    store.event('observation_result',result)
    return result
