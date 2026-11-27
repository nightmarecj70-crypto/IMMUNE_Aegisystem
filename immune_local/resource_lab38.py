"""Recolector Linux y puerta aplicada solo a auxiliares AST propios."""
from collections import Counter
from dataclasses import asdict
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from .resource_monitor import process_sample, temperature_sample, distribution
from .resource_policy38 import AdmissionGate, Budget

ROOT = Path(__file__).resolve().parents[1]

def observe():
    errors = []
    try:
        from .low_memory import guest_memory
        available = guest_memory()['MemAvailable_mib']
    except (OSError, ValueError) as exc:
        available = None; errors.append('memory:' + type(exc).__name__)
    try:
        own = process_sample(os.getpid())
    except (OSError, ValueError) as exc:
        own = {'cpu_seconds': None, 'rss_mib': None}; errors.append('monitor:' + type(exc).__name__)
    raw = temperature_sample()
    # Solo coretemp tiene conversión revisada en esta primera entrega.
    # Otros sensores no se convierten en una temperatura válida para admitir carga profunda.
    reviewed = [item for item in raw['readings'] if item['device'] == 'coretemp']
    return {'available_mib': available, 'monitor_cpu_seconds': own['cpu_seconds'],
            'monitor_rss_mib': own['rss_mib'],
            'temperature_celsius': max((r['celsius'] for r in reviewed), default=None),
            'temperature': {'status': 'available_reviewed_driver' if reviewed else 'unavailable_or_unreviewed',
                            'reviewed_readings': reviewed,
                            'unreviewed_readings_count': len(raw['readings']) - len(reviewed),
                            'failed_reads': raw['failed_reads'], 'source_truncated': raw['truncated'],
                            'scope': 'Linux_exposed_coretemp_not_authenticated_host'},
            'read_errors': errors}

def run_fixed_job():
    # No recibe rutas ni muestras. El auxiliar no crea descendientes ni recibe stdin.
    with tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as errors:
        child = subprocess.Popen([sys.executable, '-I', '-S', str(ROOT / 'resource_worker38.py')],
                                 stdin=subprocess.DEVNULL, stdout=output, stderr=errors,
                                 env={'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8'})
        try:
            try: child.wait(timeout=3)
            except subprocess.TimeoutExpired:
                child.kill(); child.wait(timeout=2)
                raise TimeoutError('Auxiliar fijo excedió tres segundos.')
            output.seek(0); errors.seek(0)
            raw = output.read(4097); diagnostic = errors.read(4097)
            if child.returncode or len(raw) > 4096 or diagnostic:
                raise ValueError('Auxiliar fallido/salida inválida, exit=' + str(child.returncode) + ': ' + diagnostic.decode('utf-8', 'replace')[:500])
            result = json.loads(raw)
            if result.get('status') != 'fixed_ast_completed' or result.get('iterations') != 300 or result.get('virtual_memory_limit_mib') != 128:
                raise ValueError('Control AST incompleto.')
            for key in ('cpu_seconds', 'peak_rss_mib', 'elapsed_seconds'):
                value = result.get(key)
                if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
                    raise ValueError('Métrica de auxiliar inválida.')
            return result
        finally:
            if child.poll() is None: child.kill(); child.wait(timeout=2)

def final_status(duration, jobs, errors, gaps, stops, sensor_seen, read_errors):
    if errors or gaps: return 'failed_or_interrupted'
    if stops: return 'stopped_by_policy'
    if not jobs: return 'blocked_no_jobs_admitted'
    if read_errors: return 'partial_measurements'
    prefix = 'short_scope_completed' if duration <= 60 else 'sustained_fixed_scope_completed'
    return prefix + ('_sensor_scope_only' if sensor_seen else '_temperature_unavailable')

def measure(duration=10, idle_seconds=2):
    if type(duration) is not int or not 1 <= duration <= 3600:
        raise ValueError('Duración de carga: entero de 1 a 3600 segundos.')
    if type(idle_seconds) is not int or not 1 <= idle_seconds <= 30:
        raise ValueError('Referencia en reposo: de 1 a 30 segundos.')
    gate = AdmissionGate(); start = time.monotonic(); previous = None
    previous_wall = time.time(); child_cpu = 0; samples = []; jobs = []; errors = []; gaps = []; decisions = Counter(); stops = []
    try:
        while time.monotonic() - start < duration + idle_seconds:
            began = time.monotonic(); wall = time.time(); row = observe()
            phase = 'idle' if began - start < idle_seconds else 'load'
            cpu_total = None if row['monitor_cpu_seconds'] is None else row['monitor_cpu_seconds'] + child_cpu
            cpu = None
            if previous is not None:
                elapsed = began - previous['time']
                if elapsed > 5 or wall - previous_wall > 5 or wall < previous_wall:
                    gaps.append({'monotonic_seconds': elapsed, 'wall_seconds': wall - previous_wall, 'cause_verified': False})
                if cpu_total is not None and previous['cpu'] is not None and elapsed > 0:
                    delta = cpu_total - previous['cpu']
                    if delta < 0: row['read_errors'].append('owned_cpu_counter_decreased')
                    else: cpu = 100 * delta / elapsed
            previous = {'time': began, 'cpu': cpu_total}; previous_wall = wall
            row.update(phase=phase, elapsed_seconds=round(began-start,4), cpu_percent_one_core=cpu)
            if phase == 'load':
                decision = gate.acquire(row, began, 'light'); decisions[decision['reason']] += 1
                row['decision'] = decision
                if decision['action'] == 'admit':
                    token = decision['token']; result = None
                    try:
                        result = run_fixed_job(); jobs.append(dict(id=token, **result)); child_cpu += result['cpu_seconds']
                    finally:
                        released = gate.release(token, result['peak_rss_mib'] if result is not None else None)
                    if released['action'] == 'stop': stops.append(released)
                elif decision['action'] == 'stop': stops.append(decision)
            samples.append(row)
            if stops or gaps: break
            time.sleep(max(0, 1 - (time.monotonic() - began)))
    except KeyboardInterrupt:
        errors.append('cancelled_by_operator')
    except (OSError, ValueError, TimeoutError, subprocess.SubprocessError) as exc:
        errors.append(type(exc).__name__ + ': ' + str(exc)[:500])
    sensor_seen = any(row['temperature_celsius'] is not None for row in samples)
    read_errors = sum(len(row['read_errors']) for row in samples)
    summary = {}
    for phase in ('idle', 'load'):
        group = [r for r in samples if r['phase'] == phase]
        temps = [r['temperature_celsius'] for r in group if r['temperature_celsius'] is not None]
        summary[phase] = {'samples': len(group),
            'monitor_rss_mib': distribution([r['monitor_rss_mib'] for r in group if r['monitor_rss_mib'] is not None]),
            'owned_cpu_percent_one_core': distribution([r['cpu_percent_one_core'] for r in group if r['cpu_percent_one_core'] is not None]),
            'minimum_available_mib': min((r['available_mib'] for r in group if r['available_mib'] is not None), default=None),
            'reviewed_sensor_max_celsius': max(temps, default=None)}
    return {'stage': 'master_step_38_resource_gate',
            'status': final_status(duration, len(jobs), errors, gaps, stops, sensor_seen, read_errors),
            'requested_load_seconds': duration, 'idle_seconds': idle_seconds,
            'elapsed_seconds': round(time.monotonic()-start,4), 'budget': asdict(Budget()),
            'completed_jobs': len(jobs), 'admission_reasons': dict(decisions), 'stop_reasons': stops,
            'summary': summary, 'jobs': jobs, 'samples': samples, 'errors': errors, 'observation_gaps': gaps,
            'measurement_read_errors': read_errors, 'sensor_seen': sensor_seen,
            'host_temperature_validated': False, 'thermal_safety_validated': False,
            'full_stack_validated': False, 'step36d_status': 'pending_after_failed_runs',
            'slm_run': False, 'clamav_run': False, 'user_samples_executed': False,
            'active_rules_changed': False, 'commercial_release_ready': False,
            'scope': 'fixed_AST_auxiliaries_only_gate_per_instance',
            'limitation': 'No regulación global de CPU ni garantía térmica. Umbrales de laboratorio, no límites del fabricante. '
            'MemAvailable es una estimación del Linux invitado. CPU propia incluye monitor y auxiliares terminados; '
            'RSS del monitor muestreado y RSS pico de auxiliares por separado. Sin temperatura autenticada del host, '
            'SLM, ClamAV, navegador, servicio instalado, consumo eléctrico, ARM físico ni 48h. '
            'Una sola tarea por instancia; otras instancias y procesos pueden competir por recursos.'}
