"""Contrastes de ABI y del filtro mediante dobles: nunca ejecutan muestras."""
import ctypes
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
from immune_local.platform_audit import environment, inspect_header, inspect_binary, normalize_arch
from immune_local import sandbox_launcher


def header(machine=62):
    raw = bytearray(64); raw[:7] = b'\x7fELF\x02\x01\x01'
    struct.pack_into('<HHI', raw, 16, 3, machine, 1)
    struct.pack_into('<H', raw, 52, 64)
    return bytes(raw)


class PlatformTests(unittest.TestCase):
    def test_arch_aliases(self):
        self.assertEqual(normalize_arch('ARM64'), 'aarch64')
        self.assertEqual(normalize_arch('AMD64'), 'x86_64')
    def test_native_profiles(self):
        for arch in ('x86_64', 'aarch64'):
            self.assertTrue(environment('Linux', arch, 64, 'little')['target_supported'])
    def test_reject_os(self):
        self.assertFalse(environment('Windows', 'x86_64', 64, 'little')['target_supported'])
    def test_reject_32bit(self):
        self.assertFalse(environment('Linux', 'aarch64', 32, 'little')['target_supported'])
    def test_reject_bigendian(self):
        self.assertFalse(environment('Linux', 'aarch64', 64, 'big')['target_supported'])
    def test_unknown_arch(self):
        self.assertFalse(environment('Linux', 'riscv64', 64, 'little')['target_supported'])
    def test_x86_header(self):
        self.assertTrue(inspect_header(header(), 'x86_64')['header_compatible'])
    def test_arm_header(self):
        self.assertTrue(inspect_header(header(183), 'aarch64')['header_compatible'])
    def test_cross_arch_rejected(self):
        self.assertFalse(inspect_header(header(183), 'x86_64')['header_compatible'])
    def test_header_not_runtime(self):
        self.assertFalse(inspect_header(header(), 'x86_64')['runtime_compatible_verified'])
    def test_truncated(self):
        with self.assertRaises(ValueError): inspect_header(header()[:20], 'x86_64')
    def test_invalid_magic(self):
        with self.assertRaises(ValueError): inspect_header(b'X'*64, 'x86_64')
    def test_invalid_class(self):
        raw=bytearray(header());raw[4]=1
        with self.assertRaises(ValueError): inspect_header(raw, 'x86_64')
    def test_invalid_type(self):
        raw=bytearray(header());struct.pack_into('<H',raw,16,1)
        with self.assertRaises(ValueError): inspect_header(raw, 'x86_64')
    def test_real_file_read_only(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'engine';path.write_bytes(header());path.chmod(0o700)
            self.assertTrue(inspect_binary(path,'x86_64')['header_compatible'])
            self.assertEqual(path.read_bytes(),header())
    def test_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'engine';path.write_bytes(header());path.chmod(0o700)
            link=Path(directory)/'link';link.symlink_to(path)
            with self.assertRaises(ValueError):inspect_binary(link,'x86_64')
    def test_non_executable(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'engine';path.write_bytes(header());path.chmod(0o600)
            with self.assertRaises(ValueError):inspect_binary(path,'x86_64')


class Function:
    # Doble ctypes con atributos argtypes/restype asignables.
    def __init__(self, implementation): self.implementation=implementation
    def __call__(self,*args):return self.implementation(*args)

class FilterTests(unittest.TestCase):
    def run_filter(self, number, add_result=0, load_result=0):
        calls=[]
        class Library: pass
        lib=Library()
        lib.prctl=Function(lambda *args:0)
        lib.seccomp_init=Function(lambda *args:123)
        lib.seccomp_syscall_resolve_name=Function(lambda name:number)
        lib.seccomp_rule_add=Function(lambda *args:calls.append(args[2]) or add_result)
        lib.seccomp_load=Function(lambda *args:load_result)
        lib.seccomp_release=Function(lambda *args:None)
        with patch.object(ctypes,'CDLL',return_value=lib):sandbox_launcher.install_filter()
        return calls
    def test_pseudo_numbers_not_skipped(self):
        self.assertEqual(self.run_filter(-101),[-101]*len(sandbox_launcher.DENIED))
    def test_native_numbers_preserved(self):
        self.assertEqual(len(self.run_filter(56)),len(sandbox_launcher.DENIED))
    def test_resolution_error_blocks(self):
        with self.assertRaises(OSError):self.run_filter(-1)
    def test_undefined_blocks(self):
        with self.assertRaises(OSError):self.run_filter(-2)
    def test_rule_failure_blocks(self):
        with self.assertRaises(OSError):self.run_filter(-101,add_result=-22)
    def test_load_failure_blocks(self):
        with self.assertRaises(OSError):self.run_filter(56,load_result=-1)

if __name__=='__main__':unittest.main()
