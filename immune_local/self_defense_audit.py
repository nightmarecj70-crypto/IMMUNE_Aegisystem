"""Auditoría benigna del auxiliar propio; no blinda contra el mismo UID ni root."""
import ctypes
import errno
import fcntl
import hashlib
import json
import os
from pathlib import Path
import resource
import selectors
import signal
import stat
import subprocess
import sys
import time

from .runtime import harden

LIMITATION=('Auxiliares benignos propios, no demonio de producción ni ataque real. '
            'Permisos y dumpable=0 reducen exposición, pero no impiden señales del mismo UID, '
            'modificar código del mismo usuario ni acciones de root. El servicio se audita como '
            'plantilla, no se instala ni verifica su aislamiento activo.')


def current_guard():
    libc=ctypes.CDLL(None,use_errno=True)
    getter=libc.prctl;getter.argtypes=[ctypes.c_ulong]*5;getter.restype=ctypes.c_int
    nnp=getter(39,0,0,0,0);dumpable=getter(3,0,0,0,0)
    if nnp<0 or dumpable<0:raise OSError(ctypes.get_errno(),'prctl no verificable')
    return {'no_new_privs':nnp==1,'dumpable':dumpable,'core_limits':list(resource.getrlimit(resource.RLIMIT_CORE)),
            'nofile_limits':list(resource.getrlimit(resource.RLIMIT_NOFILE)),
            'uid':os.getuid(),'root_resistant':False,'same_uid_signal_resistant':False}


def apply_guard():
    # Reutilizar la protección existente y comprobar lecturas reales después.
    harden();os.umask(0o077)
    soft,hard=resource.getrlimit(resource.RLIMIT_NOFILE)
    cap=128 if hard==resource.RLIM_INFINITY else min(128,hard)
    resource.setrlimit(resource.RLIMIT_NOFILE,(cap,cap))
    observed=current_guard()
    if not observed['no_new_privs'] or observed['dumpable']!=0 or observed['core_limits']!=[0,0]:
        raise ValueError('Protecciones solicitadas no verificadas: auxiliar no listo')
    return observed


def open_lock(root):
    root=Path(root).absolute()
    if any(p.is_symlink() for p in (root,*root.parents)):raise ValueError('Estado con enlaces rechazado')
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    info=root.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode&0o077:
        raise ValueError('Se requiere estado privado 0700 del usuario')
    fd=os.open(root/'guard20.lock',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW|os.O_NONBLOCK,0o600)
    try:
        info=os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or info.st_uid!=os.getuid() or info.st_mode&0o177:
            raise ValueError('Lock inseguro')
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        return fd
    except Exception:os.close(fd);raise


def worker(root,mode):
    if mode not in ('control','hardened'):raise ValueError('Modo inválido')
    guard=apply_guard() if mode=='hardened' else current_guard()
    fd=open_lock(root)
    try:
        print(json.dumps({'state':'ready','pid':os.getpid(),'mode':mode,'guard':guard}),flush=True)
        deadline=time.monotonic()+8
        # Espera con select, sin bucle activo y con vida máxima de ocho segundos.
        pending=b''
        with selectors.DefaultSelector() as selector:
            selector.register(sys.stdin,selectors.EVENT_READ)
            while time.monotonic()<deadline:
                if selector.select(min(0.25,max(0,deadline-time.monotonic()))):
                    command=os.read(sys.stdin.fileno(),16)
                    pending+=command
                    if not command or pending==b'STOP\n':
                        print(json.dumps({'state':'stopped'}),flush=True);return
                    if len(pending)>16:
                        print(json.dumps({'state':'invalid_command'}),flush=True);return
        print(json.dumps({'state':'lifetime_expired'}),flush=True)
    finally:os.close(fd)


def read_line(process,timeout=3):
    data=bytearray();deadline=time.monotonic()+timeout
    with selectors.DefaultSelector() as selector:
        selector.register(process.stdout,selectors.EVENT_READ)
        while time.monotonic()<deadline:
            if not selector.select(0.05):continue
            part=os.read(process.stdout.fileno(),1)
            if not part:raise ValueError('Auxiliar terminó sin respuesta completa')
            data.extend(part)
            if len(data)>4096:raise ValueError('Salida demasiado grande')
            if part==b'\n':
                value=json.loads(data)
                if type(value) is not dict:raise ValueError('Respuesta no es objeto JSON')
                return value
    raise TimeoutError('Auxiliar sin respuesta dentro del plazo')


def start_worker(root,mode):
    script=Path(__file__).parent.parent/'self_defense_worker.py'
    process=subprocess.Popen([sys.executable,'-I',str(script),str(root),mode],
        stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,shell=False,
        env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8','LC_ALL':'C.UTF-8'},start_new_session=True)
    return process


def close_worker(process):
    # Solo objetos Popen creados por este laboratorio, nunca PID de entrada.
    if process.poll() is None:
        try:
            process.stdin.write(b'STOP\n');process.stdin.flush();process.wait(timeout=2)
        except (BrokenPipeError,OSError,subprocess.TimeoutExpired):
            process.terminate()
            try:process.wait(timeout=1)
            except subprocess.TimeoutExpired:process.kill();process.wait(timeout=1)
    process.stdin.close();process.stdout.close()


def memory_open_probe(process):
    """Abrir memoria del auxiliar propio sin leer, modificar ni inyectar bytes."""
    if process.poll() is not None:return {'status':'inconclusive','reason':'auxiliar terminado'}
    try:
        fd=os.open('/proc/'+str(process.pid)+'/mem',os.O_RDONLY|os.O_NOFOLLOW)
        os.close(fd)
        return {'status':'opened_readonly','bytes_read':0,'bytes_written':0}
    except OSError as exc:
        return {'status':'denied' if exc.errno in (errno.EPERM,errno.EACCES) else 'inconclusive',
                'errno':exc.errno,'bytes_read':0,'bytes_written':0}


def compare_memory(control,hardened):
    if control.get('status')=='opened_readonly' and hardened.get('status')=='denied':
        return 'guard_denial_observed_with_positive_control'
    if control.get('status')=='denied' and hardened.get('status')=='denied':
        return 'environment_denied_both_not_attributable_to_guard'
    if hardened.get('status')=='opened_readonly':return 'hardened_access_not_denied_in_this_environment'
    return 'inconclusive'


def service_template_audit(path):
    text=Path(path).read_text();values={};duplicates=[]
    for raw in text.splitlines():
        line=raw.strip()
        if not line or line.startswith(('#','[',';')) or '=' not in line:continue
        key,value=line.split('=',1)
        if key in values:duplicates.append(key)
        values[key]=value
    expected={'NoNewPrivileges':'yes','ProtectSystem':'strict','ProtectHome':'yes',
              'PrivateNetwork':'yes','CapabilityBoundingSet':'','AmbientCapabilities':'',
              'LimitCORE':'0','UMask':'0077','KillMode':'control-group','Restart':'on-failure'}
    checks={key:values.get(key)==value for key,value in expected.items()}
    checks['dedicated_account']=values.get('User')=='immune-local' and values.get('Group')=='immune-local'
    checks['bounded_restarts']=(values.get('StartLimitBurst')=='3' and values.get('StartLimitIntervalSec')=='60' and values.get('RestartSec')=='5')
    return {'sha256':hashlib.sha256(text.encode()).hexdigest(),'checks':checks,
            'template_checks_passed':all(checks.values()) and not duplicates,
            'duplicate_directives':duplicates,'runtime_enforcement_verified':False,
            'service_installed_by_this_step':False}


def run_lab(folder):
    processes=[]
    report={'stage':'master_step_20_self_defense_lab','status':'not_validated',
            'service_template':service_template_audit(Path(__file__).parent.parent/'deploy/immune-local.service'),
            'service_installed':False,'kernel_modified':False,'other_processes_targeted':False,
            'memory_bytes_read':0,'memory_bytes_written':0,'root_resistant':False,
            'same_uid_signal_resistant':False,'active_rules_changed':False,'limitation':LIMITATION}
    try:
        control=start_worker(folder/'control','control');processes.append(control)
        control_ready=read_line(control)
        guarded=start_worker(folder/'guarded','hardened');processes.append(guarded)
        guarded_ready=read_line(guarded)
        for p,ready in ((control,control_ready),(guarded,guarded_ready)):
            if ready.get('state')!='ready' or ready.get('pid')!=p.pid:raise ValueError('Identidad auxiliar no coincide')
        report['guard']=guarded_ready['guard']
        report['memory_control']=memory_open_probe(control)
        report['memory_hardened']=memory_open_probe(guarded)
        report['memory_comparison']=compare_memory(report['memory_control'],report['memory_hardened'])
        duplicate=start_worker(folder/'guarded','hardened');processes.append(duplicate)
        duplicate_message=read_line(duplicate);duplicate.wait(timeout=2)
        report['duplicate_instance_refused']=duplicate_message.get('state')=='lock_refused' and duplicate.returncode==1
        control.stdin.write(b'STOP\n');control.stdin.flush()
        stopped=read_line(control);control.wait(timeout=2)
        report['orderly_stop_verified']=stopped.get('state')=='stopped' and control.returncode==0
        # Demostrar una brecha sobre NUESTRO auxiliar ficticio, nunca sobre IMMUNE
        # instalado o procesos ajenos. Sin datos reales ni trabajos reales.
        guarded.send_signal(signal.SIGTERM);guarded.wait(timeout=2)
        report['same_uid_sigterm_stopped_lab_helper']=guarded.returncode==-signal.SIGTERM
        guard=report['guard']
        verified=(guard['no_new_privs'] is True and guard['dumpable']==0 and guard['core_limits']==[0,0]
                  and guard['uid']!=0 and report['duplicate_instance_refused']
                  and report['orderly_stop_verified'] and report['same_uid_sigterm_stopped_lab_helper']
                  and report['service_template']['template_checks_passed'])
        report['status']='runtime_settings_verified_with_security_gaps' if verified else 'not_validated'
        report['security_gaps']=['Same UID can terminate the helper','Same UID can modify user-owned code/state',
                                 'Root resistance not implemented','System service enforcement not validated']
    finally:
        for process in processes:close_worker(process)
    return report
