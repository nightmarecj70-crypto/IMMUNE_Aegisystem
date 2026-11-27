"""Carga reproducible de texto ficticio: medir el AST sin ejecutar muestras."""
import hashlib
import json
import math
from pathlib import Path
import statistics
import sys
import time
from .batch_analysis import analyze_batch
from .runtime import bounded_run

LIMITATION = ('Repositorio sintético del proyecto; no repositorio externo ni prueba independiente. '
              'Mide lectura, fragmentación, AST y escritura del auxiliar con pausas. '
              'No mide SLM, ClamAV, navegación, temperatura ni RAM real. '
              'Finalización no demuestra cobertura semántica ni protección.')


def validate_options(files, file_bytes, runs, timeout):
    # Presupuestos cerrados: no recorrer ni ejecutar proyectos del usuario.
    for value, low, high in ((files, 1, 32), (file_bytes, 1024, 262144),
                             (runs, 1, 5), (timeout, 1, 300)):
        if type(value) is not int or not low <= value <= high:
            raise ValueError('Opciones fuera de presupuesto: archivos 1..32, bytes 1024..262144, repeticiones 1..5, plazo 1..300.')


def create_repository(folder, files, file_bytes):
    validate_options(files, file_bytes, 1, 1)
    folder.mkdir(mode=0o700)
    paths = []; manifest = []
    for index in range(files):
        # La llamada de revisión es solo texto. Nunca importar estos archivos.
        header = (b'def compute(user_input):\n    return eval(user_input)\n'
                  if index % 4 == 0 else b'def add(a, b):\n    return a + b\n')
        unit = b'# Relleno ficticio para carga reproducible del analizador.\nvalue = 1 + 2\n'
        count, remainder = divmod(file_bytes - len(header), len(unit))
        raw = header + unit * count + (b'#' + b' ' * (remainder - 2) + b'\n'
                                     if remainder >= 2 else b'\n' * remainder)
        path = folder / ('module_%02d.py' % index)
        with path.open('xb') as out: out.write(raw)
        paths.append(path)
        manifest.append({'file_index': index, 'bytes': len(raw),
                         'sha256': hashlib.sha256(raw).hexdigest()})
    return paths, manifest


def read_summary(path):
    with path.open('rb') as source: raw = source.read(65537)
    if len(raw) > 65536: raise ValueError('Resumen demasiado grande.')
    return json.loads(raw)


def check_run(summary, rows_path, expected_files):
    # Contar todos los registros; una salida parcial nunca se presenta aprobada.
    items = summary.get('files', [])
    if summary.get('status') != 'completed' or len(items) != expected_files:
        return False
    if any(item.get('file_index') != i or item.get('status') != 'completed'
           for i, item in enumerate(items)): return False
    for key in ('samples_executed', 'slm_run', 'active_rules_changed', 'zero_day_confirmed'):
        if summary.get(key) is not False: return False
    counts = [0] * expected_files; size = 0
    with rows_path.open('rb') as rows:
        while True:
            line = rows.readline(65537)
            if not line: break
            size += len(line)
            if len(line) > 65536 or size > 8 * 1024 * 1024:
                raise ValueError('Registros fuera de presupuesto.')
            record = json.loads(line); index = record['file_index']
            if type(index) is not int or not 0 <= index < expected_files: return False
            if record['chunk']['index'] != counts[index]: return False
            counts[index] += 1
    return (counts == [item.get('chunks') for item in items]
            and sum(counts) == summary.get('chunks') and size == summary.get('report_bytes'))


def worker(folder):
    config = read_summary(folder / 'config.json')
    validate_options(config['files'], config['file_bytes'], config['runs'], config['timeout'])
    paths = [folder / 'source' / ('module_%02d.py' % i) for i in range(config['files'])]
    for run in range(config['runs']):
        print('Repetición %d/%d: analizando texto ficticio.' % (run + 1, config['runs']), flush=True)
        with (folder / ('windows_%d.jsonl' % run)).open('x', encoding='utf-8') as output:
            summary = analyze_batch(paths, output, max_chunks=5000, pause_seconds=0.001,
                                    max_output_bytes=8 * 1024 * 1024)
        (folder / ('run_%d.json' % run)).write_text(json.dumps(summary), encoding='utf-8')
        if summary['status'] != 'completed': return 1
    return 0


def run_stress(folder, script, files=16, file_bytes=131072, runs=3, timeout=90):
    validate_options(files, file_bytes, runs, timeout)
    paths, manifest = create_repository(folder / 'source', files, file_bytes)
    config = {'files': files, 'file_bytes': file_bytes, 'runs': runs, 'timeout': timeout}
    (folder / 'config.json').write_text(json.dumps(config), encoding='utf-8')
    report = {'stage': 'master_step_11_batch_stress', 'status': 'incomplete',
              'workload': {'kind': 'project_synthetic_repository', 'files': files,
                           'source_bytes': sum(x['bytes'] for x in manifest), 'manifest': manifest},
              'runs_requested': runs, 'runs': [], 'samples_executed': False, 'slm_run': False,
              'active_rules_changed': False, 'zero_day_confirmed': False,
              'ram_measured': False, 'temperature_measured': False,
              'requested_limits': {'worker_virtual_memory_mb': 512, 'worker_wall_seconds': timeout,
                                   'max_chunks_per_run': 5000, 'max_report_bytes_per_run': 8388608,
                                   'pause_per_chunk_seconds': 0.001, 'priority': 'nice +10'},
              'limitation': LIMITATION}
    start = time.monotonic()
    try:
        code, diagnostics = bounded_run([sys.executable, str(script), '_worker', '--job', str(folder)],
                                        timeout=timeout, memory_mb=512, output_limit=8192)
        report['worker_exit_code'] = code
        for run in range(runs):
            summary_path = folder / ('run_%d.json' % run)
            if not summary_path.exists(): break
            summary = read_summary(summary_path)
            valid = check_run(summary, folder / ('windows_%d.jsonl' % run), files)
            seconds = summary['elapsed_seconds']
            if not isinstance(seconds, (float, int)) or not math.isfinite(seconds) or seconds <= 0:
                raise ValueError('Tiempo inválido.')
            report['runs'].append({'index': run, 'accounting_valid': valid,
                'elapsed_seconds': seconds, 'source_mib_per_second': round(report['workload']['source_bytes'] / 1048576 / seconds, 4),
                'chunks': summary['chunks'], 'windows_with_signal': summary['windows_with_signal'],
                'partial_windows': summary['partial_windows'], 'parse_error_windows': summary['parse_error_windows'],
                'report_bytes': summary['report_bytes'], 'coverage_complete': False})
        # Las muestras deben permanecer idénticas después de todas las lecturas.
        report['source_unchanged'] = all(hashlib.sha256(p.read_bytes()).hexdigest() == m['sha256']
                                         for p, m in zip(paths, manifest))
        if code == 0 and len(report['runs']) == runs and all(r['accounting_valid'] for r in report['runs']) and report['source_unchanged']:
            report['status'] = 'completed'
            times = [r['elapsed_seconds'] for r in report['runs']]
            report['timing'] = {'min_seconds': min(times), 'median_seconds': statistics.median(times),
                                'max_seconds': max(times), 'includes_pause_and_report_io': True,
                                'cold_disk_cache_verified': False}
        else: report['reason'] = 'worker_or_accounting_incomplete'
    except (OSError, ValueError, KeyError, TypeError, TimeoutError) as exc:
        report['reason'] = type(exc).__name__
    report['supervised_seconds'] = round(time.monotonic() - start, 4)
    return report
