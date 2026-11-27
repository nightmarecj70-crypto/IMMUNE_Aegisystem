"""Pico RSS del propio auxiliar Linux: no confundirlo con memoria virtual."""
import hashlib
import json
from pathlib import Path
import resource
import sys
import time
from .batch_analysis import analyze_batch
from .batch_stress import create_repository, validate_options, read_summary, check_run
from .runtime import bounded_run

PROFILES = (128, 256)
LIMITATION = ('Carga sintética del proyecto y solo auxiliar AST. getrusage mide el máximo RSS '
              'de la vida del proceso, incluidos arranque e importaciones, no RSS actual ni memoria '
              'exclusiva del análisis. RLIMIT_AS limita espacio virtual, no reserva RAM. '
              'No mide todo IMMUNE, SLM, caché del SO, host Windows, temperatura, fugas ni un equipo completo de 2 GB.')


def memory_snapshot():
    if sys.platform != 'linux': raise ValueError('La conversión de ru_maxrss requiere Linux.')
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    soft, hard = resource.getrlimit(resource.RLIMIT_AS)
    if type(peak) is not int or peak <= 0: raise ValueError('Pico RSS no disponible.')
    return {'process_lifetime_peak_rss_kib': peak, 'process_lifetime_peak_rss_mib': round(peak / 1024, 4),
            'address_space_soft_bytes': soft, 'address_space_hard_bytes': hard}


def valid_measurements(measurements, expected_mb, runs):
    if not isinstance(measurements, dict) or measurements.get('method') != 'linux_getrusage_self_ru_maxrss': return False
    if measurements.get('unit') != 'KiB on Linux': return False
    snapshots = measurements.get('snapshots', [])
    if not isinstance(snapshots, list) or len(snapshots) != runs + 1: return False
    previous = 0
    for i, item in enumerate(snapshots):
        if not isinstance(item, dict) or type(item.get('after_runs')) is not int or item['after_runs'] != i: return False
        peak = item.get('process_lifetime_peak_rss_kib')
        if type(peak) is not int or peak <= 0 or peak < previous: return False
        previous = peak
        mib = item.get('process_lifetime_peak_rss_mib')
        if type(mib) not in (int, float) or mib != round(peak / 1024, 4): return False
        for key in ('address_space_soft_bytes', 'address_space_hard_bytes'):
            if item.get(key) != expected_mb * 1048576: return False
    return True


def memory_worker(folder):
    config = read_summary(folder / 'config.json')
    validate_options(config['files'], config['file_bytes'], config['runs'], config['timeout'])
    if config['memory_mb'] not in PROFILES: raise ValueError('Perfil de memoria no admitido.')
    measurements = {'method': 'linux_getrusage_self_ru_maxrss', 'unit': 'KiB on Linux',
                    'snapshots': [dict(after_runs=0, **memory_snapshot())]}
    paths = [folder / 'source' / ('module_%02d.py' % i) for i in range(config['files'])]
    for run in range(config['runs']):
        with (folder / ('windows_%d.jsonl' % run)).open('x', encoding='utf-8') as output:
            summary = analyze_batch(paths, output, max_chunks=5000, pause_seconds=0.001,
                                    max_output_bytes=8 * 1024 * 1024)
        (folder / ('run_%d.json' % run)).write_text(json.dumps(summary), encoding='utf-8')
        measurements['snapshots'].append(dict(after_runs=run + 1, **memory_snapshot()))
        # Conservar cada lectura: una interrupción no crea un resultado completo.
        (folder / 'memory.json').write_text(json.dumps(measurements), encoding='utf-8')
        if summary['status'] != 'completed': return 1
    return 0


def measure_profile(folder, script, memory_mb, files=16, file_bytes=131072, runs=3, timeout=90):
    validate_options(files, file_bytes, runs, timeout)
    if type(memory_mb) is not int or memory_mb not in PROFILES: raise ValueError('Perfil: 128 o 256 MiB.')
    paths, manifest = create_repository(folder / 'source', files, file_bytes)
    config = {'files': files, 'file_bytes': file_bytes, 'runs': runs, 'timeout': timeout, 'memory_mb': memory_mb}
    (folder / 'config.json').write_text(json.dumps(config), encoding='utf-8')
    result = {'status': 'incomplete', 'requested_virtual_memory_mb': memory_mb,
              'source_bytes': files * file_bytes, 'manifest': manifest, 'runs': [],
              'ram_measured': False, 'memory_limit_verified': False}
    start = time.monotonic()
    try:
        code, _ = bounded_run([sys.executable, str(script), '_worker', '--job', str(folder)],
                              timeout=timeout, memory_mb=memory_mb, output_limit=8192)
        result['worker_exit_code'] = code
        for run in range(runs):
            path = folder / ('run_%d.json' % run)
            if not path.exists(): break
            summary = read_summary(path)
            valid = check_run(summary, folder / ('windows_%d.jsonl' % run), files)
            result['runs'].append({'index': run, 'accounting_valid': valid,
                'chunks': summary['chunks'], 'partial_windows': summary['partial_windows'],
                'parse_error_windows': summary['parse_error_windows'], 'elapsed_seconds': summary['elapsed_seconds'],
                'coverage_complete': False})
        if (folder / 'memory.json').exists():
            measurements = read_summary(folder / 'memory.json')
            result['measurements'] = measurements
            verified = valid_measurements(measurements, memory_mb, runs)
            result['ram_measured'] = verified
            result['memory_limit_verified'] = verified
            if verified:
                result['worker_peak_rss_mib'] = measurements['snapshots'][-1]['process_lifetime_peak_rss_mib']
        result['source_unchanged'] = all(hashlib.sha256(p.read_bytes()).hexdigest() == m['sha256']
                                        for p, m in zip(paths, manifest))
        if (code == 0 and len(result['runs']) == runs and all(r['accounting_valid'] for r in result['runs'])
                and result['ram_measured'] and result['source_unchanged']):
            result['status'] = 'completed'
        else: result['reason'] = 'worker_measurements_or_accounting_incomplete'
    except (OSError, ValueError, KeyError, TypeError, TimeoutError) as exc:
        result['reason'] = type(exc).__name__
    result['supervised_seconds'] = round(time.monotonic() - start, 4)
    return result


def evaluate_memory(folder, script, files=16, file_bytes=131072, runs=3, timeout=90):
    validate_options(files, file_bytes, runs, timeout)
    report = {'stage': 'master_step_12_batch_memory', 'status': 'incomplete',
              'profiles': [], 'workload': {'kind': 'project_synthetic_repository', 'files': files,
              'source_bytes_per_profile': files * file_bytes, 'runs_per_profile': runs},
              'samples_executed': False, 'slm_run': False, 'active_rules_changed': False,
              'zero_day_confirmed': False, 'temperature_measured': False,
              'whole_system_ram_measured': False, 'memory_leak_test': False,
              'limitation': LIMITATION}
    for budget in PROFILES:
        private = folder / ('profile_%d' % budget); private.mkdir(mode=0o700)
        print('Perfil %d MiB de memoria virtual: analizando %d veces.' % (budget, runs), flush=True)
        report['profiles'].append(measure_profile(private, script, budget, files, file_bytes, runs, timeout))
    report['ram_measured'] = all(p['ram_measured'] for p in report['profiles'])
    if all(p['status'] == 'completed' for p in report['profiles']): report['status'] = 'completed'
    return report
