"""Intercepción de apertura: exclusivamente archivo benigno temporal propio."""
import ctypes,errno,hashlib,json,os,pwd,select,struct,subprocess,sys,tempfile,time
from pathlib import Path

FAN_OPEN_PERM=0x10000
FAN_Q_OVERFLOW=0x4000
FAN_ALLOW=1
FAN_DENY=2
META=struct.Struct('=IBBHQii')
RESPONSE=struct.Struct('=iI')
CONTENT=b'IMMUNE_FANOTIFY_FIXED_BENIGN_CONTROL\n'
CONSUMER="""import errno,hashlib,json,sys
try:
 with open(sys.argv[1], 'rb') as f: data=f.read(128)
 print(json.dumps({'opened':True,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}))
except OSError as e:
 print(json.dumps({'opened':False,'errno':e.errno,'bytes':0}))
"""

class Unavailable(RuntimeError):pass

def parse_events(raw):
    if type(raw) is not bytes or not 0<len(raw)<=4096:raise ValueError('Buffer inválido.')
    events=[];offset=0;fds=set()
    while offset<len(raw):
        if len(raw)-offset<META.size:raise ValueError('Metadata truncada.')
        length,version,reserved,metadata,mask,fd,pid=META.unpack_from(raw,offset)
        if version!=3 or length!=META.size or metadata!=META.size:raise ValueError('ABI/formato no admitido.')
        if mask&FAN_Q_OVERFLOW:raise ValueError('Cola desbordada: ensayo inconcluso.')
        if mask!=FAN_OPEN_PERM or fd<0 or pid<=0 or fd in fds:raise ValueError('Evento inesperado.')
        fds.add(fd);events.append({'fd':fd,'pid':pid,'mask':mask});offset+=length
    return events

def permission(event, expected_pid, content, allow):
    # Decidir sobre descriptor del kernel, no sobre una ruta que podría cambiar.
    exact=(event['pid']==expected_pid and content==CONTENT)
    return FAN_ALLOW if exact and allow is True else FAN_DENY

class Fanotify:
    def __init__(self,path):
        if sys.platform!='linux' or sys.byteorder!='little':raise Unavailable('Linux little-endian requerido.')
        path=Path(path).absolute()
        if any(p.is_symlink() for p in [path,*path.parents]) or not path.is_file():raise ValueError('Solo archivo regular sin enlaces.')
        self.fd=None
        libc=ctypes.CDLL(None,use_errno=True)
        try:init=libc.fanotify_init;mark=libc.fanotify_mark
        except AttributeError as exc:raise Unavailable('libc sin fanotify.') from exc
        init.argtypes=[ctypes.c_uint,ctypes.c_uint];init.restype=ctypes.c_int
        mark.argtypes=[ctypes.c_int,ctypes.c_uint,ctypes.c_ulonglong,ctypes.c_int,ctypes.c_char_p];mark.restype=ctypes.c_int
        fd=init(0x1|0x2|0x4,os.O_RDONLY|os.O_CLOEXEC) # CLOEXEC, NONBLOCK, CLASS_CONTENT
        if fd<0:raise Unavailable('fanotify_init: '+os.strerror(ctypes.get_errno()))
        self.fd=fd
        if mark(fd,0x1|0x4,FAN_OPEN_PERM,-100,os.fsencode(path))<0:
            error=ctypes.get_errno();self.close();raise Unavailable('fanotify_mark: '+os.strerror(error))
    def close(self):
        if self.fd is not None:os.close(self.fd);self.fd=None
    def respond(self,event,decision):
        if decision not in (FAN_ALLOW,FAN_DENY):raise ValueError('Respuesta inválida.')
        raw=RESPONSE.pack(event['fd'],decision)
        if os.write(self.fd,raw)!=len(raw):raise OSError('Respuesta incompleta.')

    def observe(self,process,allow,timeout=3):
        deadline=time.monotonic()+timeout;observations=[]
        while time.monotonic()<deadline:
            remaining=deadline-time.monotonic()
            ready,_,_=select.select([self.fd],[],[],max(0,remaining))
            if not ready:break
            events=parse_events(os.read(self.fd,4096))
            for event in events:
                try:
                    content=os.pread(event['fd'],len(CONTENT)+1,0)
                    decision=permission(event,process.pid,content,allow)
                    self.respond(event,decision)
                    observations.append({'pid_matches_consumer':event['pid']==process.pid,'content_matches':content==CONTENT,
                                         'decision':'allow' if decision==FAN_ALLOW else 'deny'})
                finally:os.close(event['fd'])
            if observations:break
        if len(observations)!=1 or not observations[0]['pid_matches_consumer'] or not observations[0]['content_matches']:
            raise ValueError('No se observó una solicitud exacta del consumidor propio.')
        out,err=process.communicate(timeout=max(0.1,deadline-time.monotonic()))
        if process.returncode!=0 or len(out)>1024 or err:raise ValueError('Consumidor fijo falló.')
        result=json.loads(out)
        if not isinstance(result,dict):raise ValueError('Respuesta del consumidor inválida.')
        passed=(result.get('opened') is True and result.get('bytes')==len(CONTENT) and result.get('sha256')==hashlib.sha256(CONTENT).hexdigest()) if allow else (result.get('opened') is False and result.get('bytes')==0 and result.get('errno') in (errno.EPERM,errno.EACCES))
        return {'passed':passed,'permission_events':observations,'consumer':result}

def run_case(path,operator,allow):
    watcher=Fanotify(path);process=None
    try:
        # El consumidor lee datos fijos: no ejecuta código aportado. Solo él baja UID.
        def drop():os.setgroups([]);os.setgid(operator.pw_gid);os.setuid(operator.pw_uid)
        process=subprocess.Popen(['/usr/bin/python3','-I','-S','-c',CONSUMER,str(path)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,preexec_fn=drop,close_fds=True)
        return watcher.observe(process,allow)
    finally:
        # Terminar únicamente nuestro consumidor antes de cerrar el grupo.
        try:
            if process is not None and process.poll() is None:
                process.kill();process.communicate(timeout=2)
        finally:watcher.close()


def run_lab(operator_name):
    if os.getuid()!=0:raise ValueError('Este ensayo de permisos requiere sudo; no iniciar IMMUNE general como root.')
    operator=pwd.getpwnam(operator_name)
    if operator.pw_uid==0:raise ValueError('Consumidor debe ser usuario normal.')
    result={'stage':'master_step_33_single_file_open_permission','status':'incomplete','scope':'one_generated_benign_file_only',
      'global_monitoring':False,'service_installed':False,'malware_used':False,'arbitrary_code_executed':False,
      'commercial_release_ready':False,'watcher_crash_fail_closed':False,
      'limitation':'FAN_OPEN_PERM en un inode propio, sin motor antivirus/SLM. No intercepta todo el equipo, lectura ya abierta, mmap o datos copiados. Cerrar el grupo puede autorizar solicitudes pendientes; no es fail-closed frente a caída. No sustituye bloqueo global ni análisis de intención.'}
    with tempfile.TemporaryDirectory(prefix='immune-fan33-',dir='/var/tmp') as folder:
        root=Path(folder);root.chmod(0o755);path=root/'fixed-control.txt';path.write_bytes(CONTENT);path.chmod(0o444)
        try:
            denied=run_case(path,operator,False)
            allowed=run_case(path,operator,True)
            unchanged=path.read_bytes()==CONTENT
            result.update(status='passed_fixed_open_permissions' if denied['passed'] and allowed['passed'] and unchanged else 'failed',
                          denied=denied,allowed=allowed,generated_control_unchanged=unchanged,consumer_uid=operator.pw_uid)
        except Unavailable as exc:result.update(status='unavailable',reason=str(exc))
        except (OSError,ValueError,subprocess.SubprocessError) as exc:result.update(status='inconclusive',reason=str(exc))
    return result
