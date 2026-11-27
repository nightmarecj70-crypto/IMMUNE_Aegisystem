"""Lanzador confiable: filtros antes de ejecutar la copia autorizada."""
import ctypes
import errno
import json
from pathlib import Path
import resource
import sys

DENIED = ('fork', 'vfork', 'clone', 'clone3', 'execve', 'execveat', 'unshare', 'setns',
          'ptrace', 'mount', 'umount2', 'pivot_root', 'bpf', 'userfaultfd', 'io_uring_setup',
          'keyctl', 'add_key', 'request_key')


def install_filter():
    # Resolver por nombre con libseccomp: no asumir números de syscall x86.
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(38, 1, 0, 0, 0) != 0: raise OSError('No se pudo activar no_new_privs.')
    lib = ctypes.CDLL('libseccomp.so.2')
    lib.seccomp_init.argtypes = [ctypes.c_uint32]; lib.seccomp_init.restype = ctypes.c_void_p
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]; lib.seccomp_syscall_resolve_name.restype = ctypes.c_int
    lib.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]
    lib.seccomp_rule_add.restype = ctypes.c_int
    lib.seccomp_load.argtypes = [ctypes.c_void_p]; lib.seccomp_load.restype = ctypes.c_int
    lib.seccomp_release.argtypes = [ctypes.c_void_p]
    context = lib.seccomp_init(0x7fff0000)  # SCMP_ACT_ALLOW; perfil restrictivo para proceso único.
    if not context: raise OSError('No se pudo crear el filtro.')
    try:
        for name in DENIED:
            number = lib.seccomp_syscall_resolve_name(name.encode('ascii'))
            # Los pseudo números negativos válidos se pasan a libseccomp; no se omiten reglas.
            if -99 <= number < 0: raise OSError('Syscall no reconocida; no se ejecuta la muestra: ' + name)
            if lib.seccomp_rule_add(context, 0x00050000 | errno.EPERM, number, 0) != 0:
                raise OSError('No se pudo añadir una restricción.')
        if lib.seccomp_load(context) != 0: raise OSError('No se pudo activar el filtro.')
    finally:
        lib.seccomp_release(context)
    return {'process_creation_denied': True, 'native_exec_denied': True,
            'no_new_privs': True, 'filter_loaded': True}


def main():
    if len(sys.argv) != 2: return 2
    # --probe solo prueba el filtro en un auxiliar separado, nunca en el padre.
    if sys.argv[1] == '--probe':
        import os
        install_filter()
        try: os.fork()
        except PermissionError:
            try: os.execv('/usr/bin/true', ['true'])
            except PermissionError:
                print(json.dumps({'fork_denied': True, 'exec_denied': True})); return 0
            return 1
        return 1
    path = Path(sys.argv[1])
    raw = path.read_bytes()
    if len(raw) > 65536: raise ValueError('Copia demasiado grande.')
    code = compile(raw, str(path), 'exec')
    resource.setrlimit(resource.RLIMIT_FSIZE, (1048576, 1048576))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    policy = install_filter()
    # Primera línea emitida antes de la muestra. Todo lo posterior es no confiable.
    print('IMMUNE_POLICY:' + json.dumps(policy, sort_keys=True), flush=True)
    sys.argv = [str(path)]
    exec(code, {'__name__': '__main__', '__file__': str(path), '__builtins__': __builtins__})
    return 0

if __name__ == '__main__': raise SystemExit(main())
