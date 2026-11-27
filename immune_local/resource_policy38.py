"""Admisión cooperativa por instancia; solo regula trabajos que pasan por esta puerta."""
from dataclasses import dataclass, asdict
import math

@dataclass(frozen=True)
class Budget:
    min_available_mib: int = 384
    worker_virtual_mib: int = 128
    max_worker_rss_mib: int = 96
    cpu_pause_percent_one_core: int = 50
    pause_celsius: int = 75
    resume_celsius: int = 65
    stop_celsius: int = 85
    cooldown_seconds: int = 5
    min_launch_interval_seconds: int = 2

    def __post_init__(self):
        values = asdict(self)
        if any(type(v) is not int or v <= 0 for v in values.values()):
            raise ValueError('Presupuestos deben ser enteros positivos.')
        if not self.resume_celsius < self.pause_celsius < self.stop_celsius <= 100:
            raise ValueError('Umbrales térmicos incoherentes.')
        if not self.max_worker_rss_mib <= self.worker_virtual_mib <= 512:
            raise ValueError('Presupuesto de auxiliar fuera del perfil.')

class AdmissionGate:
    def __init__(self, budget=Budget()):
        self.budget = budget
        self.active = None
        self.next_id = 1
        self.last_launch = None
        self.last_now = None
        self.resume_after = 0
        self.hot = False
        self.stopped = False

    def acquire(self, metrics, now, workload='light'):
        if workload not in ('light', 'deep'):
            raise ValueError('Clase de trabajo desconocida.')
        if type(now) not in (int, float) or not math.isfinite(now) or now < 0:
            raise ValueError('Reloj monotónico inválido.')
        if self.last_now is not None and now < self.last_now:
            raise ValueError('Reloj monotónico retrocedió.')
        self.last_now = now
        if self.stopped:
            return {'action': 'stop', 'reason': 'latched_stop'}
        if self.active is not None:
            return {'action': 'defer', 'reason': 'one_active_job'}
        available = metrics.get('available_mib')
        cpu = metrics.get('cpu_percent_one_core')
        temp = metrics.get('temperature_celsius')
        if any(value is not None and (type(value) not in (int, float) or not math.isfinite(value))
               for value in (available, cpu, temp)):
            return {'action': 'defer', 'reason': 'invalid_measurement'}
        if available is not None and available < 0 or cpu is not None and cpu < 0:
            return {'action': 'defer', 'reason': 'invalid_measurement'}
        if temp is not None and not -40 <= temp <= 150:
            return {'action': 'defer', 'reason': 'invalid_measurement'}
        if temp is not None and temp >= self.budget.stop_celsius:
            self.stopped = True
            return {'action': 'stop', 'reason': 'temperature_stop'}
        if temp is not None and temp >= self.budget.pause_celsius:
            self.hot = True
            self.resume_after = now + self.budget.cooldown_seconds
            return {'action': 'defer', 'reason': 'temperature_pause'}
        if self.hot:
            if temp is None or temp > self.budget.resume_celsius:
                return {'action': 'defer', 'reason': 'temperature_recovery_not_observed'}
            self.hot = False
        if available is None:
            return {'action': 'defer', 'reason': 'memory_unavailable'}
        if available < self.budget.min_available_mib + self.budget.worker_virtual_mib:
            self.resume_after = now + self.budget.cooldown_seconds
            return {'action': 'defer', 'reason': 'memory_pressure'}
        if cpu is not None and cpu > self.budget.cpu_pause_percent_one_core:
            self.resume_after = now + self.budget.cooldown_seconds
            return {'action': 'defer', 'reason': 'owned_cpu_pressure'}
        if workload == 'deep' and (temp is None or cpu is None):
            return {'action': 'defer', 'reason': 'deep_measurements_unavailable'}
        if now < self.resume_after:
            return {'action': 'defer', 'reason': 'cooldown'}
        if self.last_launch is not None and now - self.last_launch < self.budget.min_launch_interval_seconds:
            return {'action': 'defer', 'reason': 'launch_rate'}
        token = self.next_id; self.next_id += 1
        self.active = token; self.last_launch = now
        return {'action': 'admit', 'reason': 'light_without_temperature' if temp is None else 'within_budget', 'token': token}

    def release(self, token, peak_rss_mib=None):
        if type(token) is not int or token != self.active:
            raise ValueError('Token ajeno o trabajo ya liberado.')
        self.active = None
        if peak_rss_mib is not None:
            if type(peak_rss_mib) not in (float, int) or not math.isfinite(peak_rss_mib) or peak_rss_mib < 0:
                self.stopped = True
                raise ValueError('RSS del auxiliar inválido.')
            if peak_rss_mib > self.budget.max_worker_rss_mib:
                self.stopped = True
                return {'action': 'stop', 'reason': 'worker_rss_budget'}
        return {'action': 'released'}
