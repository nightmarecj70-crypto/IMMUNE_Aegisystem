"""Capacidades por plataforma; una declaración nunca equivale a prueba hardware."""
from dataclasses import dataclass, asdict
import platform
import struct
import sys
from typing import Protocol
from .platform_audit import normalize_arch

@dataclass(frozen=True)
class Profile:
    system: str
    architecture: str
    pointer_bits: int
    byteorder: str
    android_runtime: bool = False

    @classmethod
    def current(cls):
        return cls(platform.system(), normalize_arch(platform.machine()),
                   struct.calcsize('P') * 8, sys.byteorder,
                   hasattr(sys, 'getandroidapilevel'))

    @property
    def eligible(self):
        return (self.system == 'Linux' and not self.android_runtime
                and self.architecture in ('x86_64', 'aarch64')
                and self.pointer_bits == 64 and self.byteorder == 'little')

class CapabilityPort(Protocol):
    """Contrato de consulta: futuras plataformas deben aportar su propio backend."""
    def describe(self) -> dict: ...

class LinuxPort:
    def __init__(self, profile):
        if not profile.eligible:
            raise ValueError('Backend Linux de 64 bits no compatible con este perfil.')
        self.profile = profile

    def describe(self):
        return {key: 'available_for_fixed_probe' for key in
                ('ast', 'private_sqlite', 'local_socketpair', 'seccomp_helper')} | {
                'bubblewrap_trace': 'requires_explicit_probe',
                'native_engines': 'requires_explicit_probe',
                'installed_broker': 'not_tested', 'browser': 'not_tested'}

class UnsupportedPort:
    def describe(self):
        return {key: 'unsupported' for key in
                ('ast', 'private_sqlite', 'local_socketpair', 'seccomp_helper',
                 'bubblewrap_trace', 'native_engines', 'installed_broker', 'browser')}

def capability_matrix(profile):
    port = LinuxPort(profile) if profile.eligible else UnsupportedPort()
    return {'reported_environment': asdict(profile), 'eligible_linux_profile': profile.eligible,
            'capabilities': port.describe(), 'physical_hardware_authenticated': False,
            'emulation_excluded': False, 'arm_hardware_validated': False,
            'android_backend_implemented': False, 'ios_backend_implemented': False}

def classify(profile, checks):
    if not profile.eligible:
        return 'unsupported_platform'
    required = ('ast', 'private_sqlite', 'local_socketpair', 'seccomp_helper')
    if any(not isinstance(checks.get(key), dict) or checks[key].get('status') != 'passed'
           for key in required):
        return 'blocked_or_failed'
    return ('reported_arm64_fixed_checks_passed_hardware_pending'
            if profile.architecture == 'aarch64' else 'x86_fixed_checks_passed_arm_pending')
