"""Límites de procesos auxiliares y sandbox Linux sin red."""
import ctypes
import os
from pathlib import Path
import resource
import selectors
import signal
import subprocess
import time


def harden():
    libc = ctypes.CDLL(None, use_errno=True)
    for operation, value in ((38,1),(4,0)):
        if libc.prctl(operation,value,0,0,0) != 0:
            raise OSError(ctypes.get_errno(), 'No se pudo aplicar prctl')
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    return {'no_new_privs':True, 'dumpable':False, 'root_resistant':False}


def bounded_run(argv, timeout=20, memory_mb=768, output_limit=65536, separate_stderr=False):
    def limits():
        os.nice(10)
        resource.setrlimit(resource.RLIMIT_AS,(memory_mb*1024*1024,)*2)
        resource.setrlimit(resource.RLIMIT_CPU,(max(1,int(timeout)),)*2)
        resource.setrlimit(resource.RLIMIT_FSIZE,(8*1024*1024,)*2)
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE if separate_stderr else subprocess.STDOUT,
        shell=False, start_new_session=True, preexec_fn=limits,
        env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8','HOME':'/tmp','LC_ALL':'C.UTF-8'})
    output = bytearray()
    errors = bytearray()
    start = time.monotonic()
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout,selectors.EVENT_READ,output)
            if separate_stderr:
                selector.register(process.stderr,selectors.EVENT_READ,errors)
            while selector.get_map():
                if time.monotonic()-start > timeout:
                    raise TimeoutError('Se agotó el tiempo de análisis')
                for key,_ in selector.select(0.1):
                    chunk = os.read(key.fileobj.fileno(),8192)
                    if not chunk:
                        selector.unregister(key.fileobj)
                        continue
                    key.data.extend(chunk)
                    if len(output) + len(errors) > output_limit:
                        raise ValueError('Salida auxiliar demasiado grande')
            remaining = max(0.01, timeout-(time.monotonic()-start))
            try:
                code = process.wait(timeout=remaining)
            except subprocess.TimeoutExpired as exc:
                raise TimeoutError('El auxiliar no terminó dentro del plazo') from exc
        if separate_stderr:
            return code, output.decode('utf-8','replace'), errors.decode('utf-8','replace')
        return code, output.decode('utf-8','replace')
    finally:
        # Se cierra todo el grupo, incluidos posibles hijos del auxiliar.
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait()
        process.stdout.close()
        if process.stderr is not None:
            process.stderr.close()


def sandbox_argv(command, bindings=()):
    argv = ['/usr/bin/bwrap','--unshare-all','--die-with-parent','--new-session',
            '--cap-drop','ALL','--clearenv','--setenv','PATH','/usr/bin:/bin',
            '--setenv','HOME','/tmp','--setenv','LANG','C.UTF-8']
    for path in ('/usr','/bin','/lib','/lib64'):
        if Path(path).exists():
            argv += ['--ro-bind',path,path]
    argv += ['--proc','/proc','--dev','/dev','--tmpfs','/tmp','--dir','/input']
    for source, target in bindings:
        argv += ['--ro-bind',str(source),target]
    return argv + ['--chdir','/tmp','--'] + list(command)


def sandbox_probe():
    try:
        code, output = bounded_run(sandbox_argv(['/usr/bin/true']),timeout=3)
        return {'available':code==0, 'detail':output[:1000], 'network':'unshared' if code==0 else 'not_verified'}
    except (OSError, ValueError, TimeoutError) as exc:
        return {'available':False, 'detail':str(exc), 'network':'not_verified'}
