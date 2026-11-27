"""Fallos inyectados solo en auxiliar propio; sin tocar servicios instalados."""
import hashlib,json,subprocess,sys,time
MARKER=b'IMMUNE_FIXED_RECOVERY_CONTROL'
WORKER="""import hashlib,json,os,sys,time
message=json.loads(sys.stdin.readline(1024))
action=message['action']
if action=='crash': os._exit(7)
if action=='hang': time.sleep(10)
if action!='control': sys.exit(2)
print(json.dumps({'pid':os.getpid(),'sha256':hashlib.sha256(b'IMMUNE_FIXED_RECOVERY_CONTROL').hexdigest()}),flush=True)
"""
class Supervisor:
    def __init__(self):self.consumed=set();self.launches=0
    def dispatch(self,ident,action,timeout=1):
        if type(ident) is not str or not ident or action not in ('control','crash','hang'):raise ValueError('Solo trabajos fijos de laboratorio.')
        if not 0.1<=timeout<=3:raise ValueError('Plazo fuera del presupuesto.')
        if ident in self.consumed:return {'status':'replay_refused','worker_started':False}
        # Consumir antes de iniciar; fallo de arranque/resultado incierto no permite replay.
        self.consumed.add(ident);started=time.monotonic()
        process=subprocess.Popen([sys.executable,'-I','-S','-c',WORKER],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        self.launches+=1;result={'pid':process.pid,'worker_started':True,'automatic_retry':False}
        try:
            try:out,err=process.communicate(json.dumps({'action':action}).encode()+b'\n',timeout=timeout)
            except subprocess.TimeoutExpired:
                process.kill();out,err=process.communicate(timeout=2);result.update(status='timeout',own_worker_terminated=process.poll() is not None)
                return result
            if process.returncode!=0:result.update(status='worker_failed',exit_code=process.returncode);return result
            if len(out)>1024 or err:raise ValueError('Respuesta fuera del contrato.')
            value=json.loads(out)
            valid=isinstance(value,dict) and value.get('pid')==process.pid and value.get('sha256')==hashlib.sha256(MARKER).hexdigest()
            result.update(status='control_completed' if valid else 'invalid_response',exit_code=process.returncode)
            return result
        finally:
            if process.poll() is None:process.kill();process.communicate(timeout=2)
            result['elapsed_seconds']=round(time.monotonic()-started,4)

def run_demo():
    supervisor=Supervisor();initial=supervisor.dispatch('initial','control')
    crash=supervisor.dispatch('uncertain-crash','crash');replay=supervisor.dispatch('uncertain-crash','control')
    recovered=supervisor.dispatch('new-after-crash','control')
    timeout=supervisor.dispatch('uncertain-timeout','hang',0.3);replay_timeout=supervisor.dispatch('uncertain-timeout','control')
    final=supervisor.dispatch('new-after-timeout','control')
    checks={'initial_control':initial['status']=='control_completed','crash_observed':crash['status']=='worker_failed' and crash.get('exit_code')==7,
      'crashed_job_not_replayed':replay['status']=='replay_refused','new_control_after_crash':recovered['status']=='control_completed' and recovered['pid']!=crash['pid'],
      'timeout_applied':timeout['status']=='timeout' and timeout.get('own_worker_terminated') is True,
      'timed_out_job_not_replayed':replay_timeout['status']=='replay_refused','new_control_after_timeout':final['status']=='control_completed' and final['pid']!=timeout['pid']}
    return {'stage':'master_step_36c_owned_helper_recovery','status':'passed_fixed_recovery' if all(checks.values()) else 'failed','checks':checks,
      'observations':{'initial':initial,'crash':crash,'replay':replay,'recovered':recovered,'timeout':timeout,'replay_timeout':replay_timeout,'final':final},
      'worker_launches':supervisor.launches,'installed_services_stopped':False,'production_worker_crash_recovery_validated':False,
      'arbitrary_samples_executed':False,'malware_used':False,'forty_eight_hours_completed':False,'commercial_release_ready':False,
      'limitation':'Supervisor de auxiliar propio y trabajos fijos, no broker/ejecutor instalados. Se inyecta salida7 y espera benigna; no se reintentan trabajos inciertos. No valida recuperación de servicio de producción, persistencia ante caída del supervisor, sandbox,48h ni eficacia comercial.'}
