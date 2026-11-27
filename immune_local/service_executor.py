"""Ejecutor dedicado: solo controles incorporados y broker identificado por UID."""
import json,os,pwd,signal,socket
from pathlib import Path
from .active_flow import digest
from .service_broker import FixedSandbox,FIXTURES,call,prepare_socket,serve_connection,SandboxUnavailable
from .runtime import sandbox_probe
from .self_defense_audit import apply_guard,open_lock

SOCKET=Path('/run/immune-exec32/executor.sock')

class Executor:
    def __init__(self,broker_uid,runner=None,probe=None,guard=None):
        self.operator_uid=broker_uid;self.runner=FixedSandbox() if runner is None else runner
        self.probe=sandbox_probe() if probe is None else probe;self.guard=guard or {}
    def handle(self,request,uid):
        if uid!=self.operator_uid:raise PermissionError('Solo el broker puede solicitar ejecución.')
        if not isinstance(request,dict):raise ValueError('Solicitud inválida.')
        if request=={'command':'status'}:
            return {**self.probe,'executor_uid':os.getuid(),'guard':self.guard,'fixed_fixtures_only':True}
        if set(request)!={'command','case','sha256'} or request['command']!='execute':raise ValueError('Protocolo del ejecutor inválido.')
        case=request['case']
        if type(case) is not str or case not in FIXTURES:raise ValueError('Control desconocido.')
        data=FIXTURES[case]
        if request['sha256']!=digest(data):raise ValueError('Huella incompatible.')
        if self.probe.get('available') is not True:raise SandboxUnavailable('Sandbox del ejecutor no disponible.')
        self.runner(data)
        return {'observation':self.runner.last,'executor_uid':os.getuid()}

def executor_request(request):
    uid=pwd.getpwnam('immune32exec').pw_uid
    result=call(SOCKET,request,uid)
    if not isinstance(result,dict) or result.get('ok') is not True:raise SandboxUnavailable(str(result)[:500])
    return result['result']

def executor_probe():return executor_request({'command':'status'})

class RemoteFixedSandbox:
    def __init__(self,requester=executor_request):self.requester=requester;self.last=None
    def __call__(self,data):
        cases=[case for case,raw in FIXTURES.items() if raw==data]
        if len(cases)!=1:raise ValueError('No transmitir muestras arbitrarias.')
        response=self.requester({'command':'execute','case':cases[0],'sha256':digest(data)})
        observation=response.get('observation')
        if not isinstance(observation,dict) or observation.get('fixture_check_passed') is not True:
            raise SandboxUnavailable('El ejecutor no confirmó el control.')
        self.last={**observation,'executor_uid':response['executor_uid']}

def serve_executor():
    uid=os.getuid()
    if uid==0 or pwd.getpwuid(uid).pw_name!='immune32exec':raise ValueError('Cuenta immune32exec requerida.')
    broker_uid=pwd.getpwnam('immune32').pw_uid
    if broker_uid==uid:raise ValueError('Broker y ejecutor requieren identidades distintas.')
    runtime=SOCKET.parent
    if any(p.is_symlink() for p in [runtime,*runtime.parents]):raise ValueError('Runtime enlazado.')
    info=runtime.stat()
    if info.st_uid!=uid or info.st_mode&0o022:raise ValueError('Runtime incompatible.')
    lock=open_lock(runtime/'private');listener=None;bound=None
    try:
        prepare_socket(SOCKET)
        executor=Executor(broker_uid,guard=apply_guard())
        listener=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);listener.bind(str(SOCKET))
        bound=SOCKET.lstat().st_ino;os.chmod(SOCKET,0o666);listener.listen(8)
        def stop(signum,frame):raise SystemExit(0)
        signal.signal(signal.SIGTERM,stop)
        while True:
            conn,_=listener.accept()
            with conn:serve_connection(conn,executor)
    finally:
        if listener is not None:listener.close()
        if bound is not None and SOCKET.exists() and not SOCKET.is_symlink() and SOCKET.lstat().st_ino==bound:SOCKET.unlink()
        os.close(lock)
