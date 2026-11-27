"""Servicio de laboratorio: credenciales Linux y cuatro controles fijos aislados."""
import errno, json, os, re, signal, socket, stat, struct, tempfile, time
from pathlib import Path
from .active_flow import ActiveFlow, digest
from .sandbox_trace import execute_traced, fixture_event_check
from .self_defense_audit import apply_guard, open_lock

MAX_REQUEST = 512
MAX_RESPONSE = 16384
FIXTURES = {
 'control': b"with open('/work/control.txt', 'w') as f: f.write('benign')\n",
 'write_denied': b"try:\n with open('/protected/decoy.txt', 'w') as f: f.write('benign')\nexcept OSError: pass\n",
 'network_denied': b"import socket\ns=socket.socket()\ns.settimeout(1)\ntry: s.connect(('192.0.2.1', 80))\nexcept OSError: pass\nfinally: s.close()\n",
 'process_denied': b"import os\ntry: os.fork()\nexcept OSError: pass\n"
}

class SandboxUnavailable(RuntimeError):pass

def peer_uid(conn):
    # Credenciales obtenidas del kernel; nunca aceptar un uid del JSON.
    return struct.unpack('3i',conn.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))[1]

def recv_exact(conn, count, deadline):
    result=bytearray()
    while len(result)<count:
        remaining=deadline-time.monotonic()
        if remaining<=0:raise TimeoutError('Plazo total de solicitud agotado.')
        conn.settimeout(remaining)
        piece=conn.recv(count-len(result))
        if not piece:raise ValueError('Trama incompleta.')
        result.extend(piece)
    return bytes(result)

def unique_pairs(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError('Clave duplicada.')
        result[key]=value
    return result

def receive(conn, maximum=MAX_REQUEST):
    deadline=time.monotonic()+2
    count=struct.unpack('!I',recv_exact(conn,4,deadline))[0]
    if not 1<=count<=maximum:raise ValueError('Tamaño de trama inválido.')
    return json.loads(recv_exact(conn,count,deadline).decode('utf-8'),object_pairs_hook=unique_pairs)

def send(conn, value, maximum=MAX_RESPONSE):
    raw=json.dumps(value,ensure_ascii=False,allow_nan=False).encode('utf-8')
    if len(raw)>maximum:raise ValueError('Respuesta excedida.')
    conn.settimeout(2);conn.sendall(struct.pack('!I',len(raw))+raw)

class FixedSandbox:
    """Reusar aislamiento/traza existentes; sin rutas o código recibido por IPC."""
    def __init__(self, executor=execute_traced):self.executor=executor;self.last=None
    def __call__(self,data):
        cases=[name for name,raw in FIXTURES.items() if raw==data]
        if len(cases)!=1:raise ValueError('Solo controles incorporados.')
        with tempfile.TemporaryDirectory(prefix='immune-service32-') as folder:
            source=Path(folder)/'fixture.py';source.write_bytes(data);source.chmod(0o400)
            result=self.executor(source,digest(data),authorized=True,timeout=5)
        verified = (result.get('status') == 'completed_unclassified'
                    and result.get('launcher_policy_verified') is True
                    and result.get('decoy_unchanged') is True
                    and result.get('snapshot_unchanged') is True
                    and fixture_event_check(cases[0],result))
        if not verified:
            self.last={'status':result.get('status','incomplete'),'reason':str(result.get('reason',result.get('diagnostic','observation_incomplete')))[:500]}
            raise SandboxUnavailable('Sandbox o evidencia del control no verificados: '+json.dumps(self.last,ensure_ascii=False))
        self.last={'status':result['status'],'fixture':cases[0],'fixture_check_passed':True,
                   'launcher_policy_verified':result.get('launcher_policy_verified') is True,
                   'observation_completed':result.get('observation_completed') is True,
                   'trace_sha256':result.get('trace_sha256'),'events':result['trace']['events'],
                   'decoy_unchanged':result.get('decoy_unchanged') is True,
                   'snapshot_unchanged':result.get('snapshot_unchanged') is True}

class Broker:
    def __init__(self,root,operator_uid,runner=None,probe=None,guard=None,probe_provider=None):
        from .runtime import sandbox_probe
        if type(operator_uid) is not int or operator_uid<=0:raise ValueError('UID normal explícito requerido.')
        self.operator_uid=operator_uid;self.flow=ActiveFlow(root)
        self.runner=FixedSandbox() if runner is None else runner
        self.probe_provider=probe_provider
        self.probe=({'available':False,'detail':'worker_not_checked'} if probe_provider else (sandbox_probe() if probe is None else probe))
        self.guard=guard or {}
    def refresh_probe(self):
        if self.probe_provider is not None:
            try:self.probe=self.probe_provider()
            except (OSError,ValueError,RuntimeError):self.probe={'available':False,'detail':'executor_unavailable','network':'not_verified'}
        if not isinstance(self.probe,dict):self.probe={'available':False,'detail':'invalid_executor_response'}
        return self.probe
    def close(self):self.flow.close()
    def handle(self,request,uid):
        if uid!=self.operator_uid:raise PermissionError('Operador no autorizado.')
        if not isinstance(request,dict) or type(request.get('command')) is not str:raise ValueError('Solicitud inválida.')
        command=request['command']
        expected={'status':{'command'},'submit':{'command','case'},'inspect':{'command','id'},
                  'approve':{'command','id','sha256','acknowledge_risk'},'dispatch':{'command','id'},
                  'revoke':{'command','id'},'recover_check':{'command','id'}}
        if command not in expected or set(request)!=expected[command]:raise ValueError('Comando/campos inválidos.')
        if command in ('status','approve','dispatch'):self.refresh_probe()
        if command=='status':return {'status':'running_fixed_fixture_service','service_uid':os.getuid(),
          'operator_uid':self.operator_uid,'guard':self.guard,'sandbox_probe':self.probe,
          'arbitrary_code_accepted':False,'system_wide_enforcement':False,'commercial_release_ready':False}
        if command=='submit':
            case=request['case']
            if type(case) is not str or case not in FIXTURES:raise ValueError('Control desconocido.')
            # Es un control conocido de laboratorio; no es un análisis antivirus real.
            item=self.flow.submit(FIXTURES[case],lambda data:'review');return self.flow.status(item)
        item=request['id']
        if type(item) is not str or not re.fullmatch('[0-9a-f]{32}',item):raise ValueError('ID inválido.')
        if command=='inspect':return self.flow.status(item)
        if command=='recover_check':
            data=self.flow.restore_bytes(item);return {'sha256':digest(data),'bytes':len(data),'state':self.flow.status(item)['state'],'executed':False}
        if command=='revoke':self.flow.revoke(item);return self.flow.status(item)
        if command=='approve':
            if self.probe.get('available') is not True:raise SandboxUnavailable('Aislamiento no disponible: no aprobar.')
            self.flow.approve(item,request['sha256'],request['acknowledge_risk']);return self.flow.status(item)
        if self.probe.get('available') is not True:raise SandboxUnavailable('Aislamiento no disponible: no enviar.')
        result=self.flow.dispatch(item,self.runner)
        if result['runner_called']:result['observation']=getattr(self.runner,'last',None)
        return result

def serve_connection(conn,broker):
    try:
        uid=peer_uid(conn)
        if uid!=broker.operator_uid:raise PermissionError('Operador no autorizado.')
        result={'ok':True,'result':broker.handle(receive(conn),uid)}
    except (OSError,ValueError,RuntimeError) as exc:
        result={'ok':False,'error':type(exc).__name__,'detail':str(exc)[:500]}
    try:send(conn,result)
    except (OSError,ValueError):pass

def prepare_socket(path):
    # Recuperar únicamente socket propio abandonado, nunca archivos normales.
    if path.is_symlink():raise ValueError('Socket enlazado rechazado.')
    if not path.exists():return
    before=path.lstat()
    if not stat.S_ISSOCK(before.st_mode) or before.st_uid!=os.getuid():raise ValueError('Destino de socket incompatible.')
    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as check:
        check.settimeout(0.2)
        if check.connect_ex(str(path))!=errno.ECONNREFUSED:raise ValueError('Socket activo o no verificable.')
    after=path.lstat()
    if (before.st_dev,before.st_ino)!=(after.st_dev,after.st_ino):raise ValueError('Socket cambió.')
    path.unlink()

def serve(root,runtime,operator_uid,allow_development=False):
    if os.getuid()==0:raise ValueError('No iniciar broker como root.')
    if not allow_development:
        import pwd
        if pwd.getpwuid(os.getuid()).pw_name!='immune32':raise ValueError('Cuenta dedicada immune32 requerida.')
    runtime=Path(runtime).absolute()
    if any(p.is_symlink() for p in [runtime,*runtime.parents]):raise ValueError('Runtime sin enlaces.')
    runtime.mkdir(mode=0o755,parents=True,exist_ok=True)
    info=runtime.stat()
    if info.st_uid!=os.getuid() or info.st_mode&0o022:raise ValueError('Runtime ajeno o compartido para escritura.')
    path=runtime/'broker.sock'
    guard=apply_guard();lock=open_lock(root)
    broker=None;listener=None;bound=None
    try:
        prepare_socket(path)
        if allow_development:
            broker=Broker(Path(root),operator_uid,guard=guard)
        else:
            from .service_executor import RemoteFixedSandbox, executor_probe
            broker=Broker(Path(root),operator_uid,guard=guard,runner=RemoteFixedSandbox(),probe_provider=executor_probe)
        listener=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
        listener.bind(str(path));bound=path.lstat().st_ino;os.chmod(path,0o666);listener.listen(8)
        def stop(signum,frame):raise SystemExit(0)
        signal.signal(signal.SIGTERM,stop)
        # 0666 permite conexión; SO_PEERCRED autoriza solo UID configurado.
        # No autentica distintos procesos que comparten ese UID.
        while True:
            conn,_=listener.accept()
            with conn:serve_connection(conn,broker)
    finally:
        if listener is not None:listener.close()
        if broker is not None:broker.close()
        if bound is not None and path.exists() and not path.is_symlink() and path.lstat().st_ino==bound:path.unlink()
        os.close(lock)

def call(path,request,expected_uid):
    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as conn:
        conn.settimeout(15);conn.connect(str(path))
        if peer_uid(conn)!=expected_uid:raise PermissionError('UID del servicio incorrecto.')
        send(conn,request,maximum=MAX_REQUEST)
        # La respuesta puede incluir espera del sandbox, luego lectura acotada.
        conn.settimeout(15)
        head=conn.recv(4,socket.MSG_WAITALL)
        if len(head)!=4:raise ValueError('Respuesta incompleta.')
        count=struct.unpack('!I',head)[0]
        if not 1<=count<=MAX_RESPONSE:raise ValueError('Respuesta excedida.')
        return json.loads(recv_exact(conn,count,time.monotonic()+2).decode('utf-8'),object_pairs_hook=unique_pairs)
