"""Auditoría de ABI Linux: no ejecuta binarios aportados ni muestras."""
import os
import platform
from pathlib import Path
import stat
import struct
import sys

ARCHES = {'x86_64': 62, 'aarch64': 183}


def normalize_arch(machine):
    # Alias frecuentes; las plataformas de 32 bits permanecen fuera de este perfil.
    return {'amd64': 'x86_64', 'arm64': 'aarch64'}.get(machine.lower(), machine.lower())


def environment(system=None, machine=None, bits=None, byteorder=None):
    system = platform.system() if system is None else system
    arch = normalize_arch(platform.machine() if machine is None else machine)
    bits = struct.calcsize('P') * 8 if bits is None else bits
    byteorder = sys.byteorder if byteorder is None else byteorder
    supported = system == 'Linux' and arch in ARCHES and bits == 64 and byteorder == 'little'
    return {'system': system, 'architecture': arch, 'pointer_bits': bits,
            'byteorder': byteorder, 'target_supported': supported,
            'hardware_execution_verified': False}


def inspect_header(raw, target):
    # Solo cabecera ELF: no asegura bibliotecas, ISA, firma ni integridad del ejecutable.
    if len(raw) < 64 or raw[:4] != b'\x7fELF':
        raise ValueError('Se requiere una cabecera ELF completa de 64 bits.')
    if raw[4:7] != bytes((2, 1, 1)):
        raise ValueError('ELF debe ser de 64 bits, little-endian y versión 1.')
    kind, machine, version = struct.unpack_from('<HHI', raw, 16)
    if kind not in (2, 3) or version != 1 or struct.unpack_from('<H', raw, 52)[0] != 64:
        raise ValueError('Tipo, versión o tamaño de cabecera ELF no admitido.')
    expected = ARCHES.get(normalize_arch(target))
    compatible = expected is not None and machine == expected
    return {'elf_machine': machine, 'target_architecture': normalize_arch(target),
            'header_compatible': compatible, 'runtime_compatible_verified': False,
            'cpu_instruction_support_verified': False, 'binary_executed': False}


def inspect_binary(path, target):
    path = Path(path).absolute()
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError('No se admiten enlaces simbólicos; utiliza la ruta real del binario.')
    # Descriptor sin seguimiento de enlaces; lectura acotada, incluso ante archivos grandes.
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or not info.st_mode & 0o111:
            raise ValueError('Se requiere un archivo regular ejecutable.')
        result = inspect_header(os.read(fd, 64), target)
    finally:
        os.close(fd)
    return result
