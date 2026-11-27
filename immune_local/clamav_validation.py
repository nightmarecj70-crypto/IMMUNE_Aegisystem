"""Paso maestro 1: validación local de dos muestras fijas, jamás ejecutadas."""
import base64
from datetime import datetime, timezone
import hashlib
import html
import json
import os
from pathlib import Path
import platform
import tempfile
import time

from .clamav import ClamAVScanner

STEP_VERSION = 'master-36d-r1.0'
# EICAR es una cadena de prueba estandarizada; no es malware ejecutable.
EICAR = base64.b64decode(
    'WDVPIVAlQEFQWzRcUFpYNTQoUF4pN0NDKTd9JEVJQ0FSLVNUQU5EQVJELUFOVElWSVJVUy1URVNULUZJTEUhJEgrSCo=')
CONTROL = b'IMMUNE: documento ficticio de control, sin instrucciones ejecutables.\n'
CASES = (('control', CONTROL, 'no_match'), ('eicar', EICAR, 'matched'))
LIMITATION = ('Dos muestras fijas: verifica la integración con ClamAV, no eficacia frente a familias '
              'de malware ni zero-days. No ejecuta muestras, no contiene procesos y no elimina archivos. '
              'Los registros locales no acreditan autoría ni son inmutables.')


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def database_snapshot(root=Path('/var/lib/clamav')):
    """Metadatos informativos del directorio habitual de Ubuntu, sin leer las bases."""
    result = {'path': str(root), 'files': [], 'errors': [], 'scope': 'metadata_only_default_ubuntu_path'}
    for name in ('daily.cvd', 'daily.cld', 'main.cvd', 'main.cld', 'bytecode.cvd', 'bytecode.cld'):
        try:
            info = (root / name).stat()
            result['files'].append({'name': name, 'size': info.st_size, 'mtime_ns': info.st_mtime_ns})
        except FileNotFoundError:
            continue
        except OSError as exc:
            result['errors'].append({'name': name, 'error': type(exc).__name__})
    return result


def case_verdict(name, scan):
    """No confundir ausencia del motor o fallo con un resultado limpio."""
    _, sample, expected = next(case for case in CASES if case[0] == name)
    if scan.get('sha256') != hashlib.sha256(sample).hexdigest():
        return 'error', 'Huella del resultado no corresponde a la muestra.'
    status = scan.get('status')
    if status == 'unavailable':
        return 'unavailable', 'Motor no disponible.'
    if status in ('error', 'inconclusive'):
        return 'inconclusive', 'El motor no completó un resultado concluyente.'
    if status not in ('matched', 'no_match'):
        return 'error', 'Estado inesperado del adaptador.'
    if status != expected:
        return 'failed', 'El resultado no coincide con el esperado para esta muestra fija.'
    if name == 'eicar' and 'eicar' not in scan.get('signature', '').lower():
        return 'failed', 'La coincidencia no identifica EICAR en su nombre de firma.'
    if not scan.get('version', '').startswith('ClamAV '):
        return 'error', 'Falta versión identificable del motor.'
    return 'passed', 'Resultado esperado observado.'


def summarize(cases):
    if len(cases) != 2 or [item['case'] for item in cases] != ['control', 'eicar']:
        return 'inconclusive'
    verdicts = {item['verdict'] for item in cases}
    for status in ('error', 'failed', 'unavailable', 'inconclusive'):
        if status in verdicts:
            return status
    versions = {item['scan']['version'] for item in cases}
    return 'passed' if verdicts == {'passed'} and len(versions) == 1 else 'inconclusive'


class Journal:
    """Registro de laboratorio: se confirma cada escritura antes de continuar."""
    def __init__(self, path):
        self.path = path
        self.sequence = 0

    def append(self, kind, data):
        self.sequence += 1
        event = {'sequence': self.sequence, 'at': utc_now(), 'kind': kind, 'data': data}
        flags = os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW
        fd = os.open(self.path, flags, 0o600)
        with os.fdopen(fd, 'a', encoding='utf-8') as handle:
            handle.write(json.dumps(event, ensure_ascii=True) + '\n')
            handle.flush()
            os.fsync(handle.fileno())


def _evaluate_once(scanner, journal, measurement='real_clamav_adapter'):
    """Inyección de scanner solo para pruebas Python; el CLI siempre crea el real."""
    report = {
        'stage': 'master_plan_step_01', 'version': STEP_VERSION, 'started_at': utc_now(),
        'measurement': measurement, 'status': 'inconclusive', 'cases': [],
        'environment': {'python': platform.python_version(), 'system': platform.system(),
                        'release': platform.release()},
        'database_before': database_snapshot(),
        'samples_executed': False, 'quarantine_exercised': False, 'deletion_exercised': False,
        'slm_run': False, 'active_rules_changed': False, 'trust_auto_added': False,
        'zero_day_confirmed': False, 'protection_certified': False, 'limitation': LIMITATION,
    }
    start = time.monotonic()
    journal.append('evaluation_started', {'version': STEP_VERSION, 'measurement': measurement})
    for name, sample, expected in CASES:
        journal.append('scan_attempt', {'case': name, 'sha256': hashlib.sha256(sample).hexdigest(),
                                        'bytes': len(sample), 'expected': expected})
        case_start = time.monotonic()
        # Se envían bytes al adaptador del proyecto, nunca una ruta a ejecutar.
        scan = scanner.scan(sample).to_dict()
        verdict, reason = case_verdict(name, scan)
        item = {'case': name, 'expected': expected, 'verdict': verdict, 'reason': reason,
                'elapsed_seconds': round(time.monotonic() - case_start, 4), 'scan': scan}
        journal.append('scan_result', item)
        report['cases'].append(item)
    report['database_after'] = database_snapshot()
    report['database_metadata_changed'] = report['database_before'] != report['database_after']
    report['status'] = summarize(report['cases'])
    if (report['database_metadata_changed'] or report['database_before'].get('errors')
            or report['database_after'].get('errors')) and report['status'] == 'passed':
        report['status'] = 'inconclusive'
    report['elapsed_seconds'] = round(time.monotonic() - start, 4)
    report['finished_at'] = utc_now()
    journal.append('evaluation_finished', {'status': report['status'], 'cases': len(report['cases'])})
    return report



def retryable_database_change(report):
    """Solo repetir dos resultados correctos cuya consistencia cambió; jamás errores reales."""
    cases = report['cases']
    if report['status'] != 'inconclusive' or len(cases) != 2:
        return False
    if any(case['verdict'] != 'passed' for case in cases):
        return False
    if report['database_before'].get('errors') or report['database_after'].get('errors'):
        return False
    return (report['database_metadata_changed'] or
            len({case['scan']['version'] for case in cases}) != 1)


def evaluate(scanner, journal, measurement='real_clamav_adapter'):
    """Dos parejas como máximo. Mantener evidencia anterior, sin desactivar FreshClam."""
    start = time.monotonic()
    attempts = []
    for index in range(2):
        report = _evaluate_once(scanner, journal, measurement)
        retryable = retryable_database_change(report)
        # Cada intento conserva sus dos resultados y los metadatos originales.
        attempts.append({key: report[key] for key in (
            'started_at', 'finished_at', 'status', 'cases', 'database_before',
            'database_after', 'database_metadata_changed', 'elapsed_seconds')})
        attempts[-1]['reason'] = ('database_consistency_changed' if retryable
                                  else 'stable_pair' if report['status'] == 'passed'
                                  else 'scan_or_validation_not_passed')
        if not retryable or index == 1:
            break
        journal.append('database_consistency_retry', {'completed_attempt': index + 1,
                        'max_attempts': 2, 'reason': 'database_consistency_changed'})
        time.sleep(2)
    report['started_at'] = attempts[0]['started_at']
    report['attempts'] = attempts
    report['attempt_count'] = len(attempts)
    report['max_attempts'] = 2
    report['retry_performed'] = len(attempts) > 1
    report['elapsed_seconds'] = round(time.monotonic() - start, 4)
    report['consistency_scope'] = 'reported_engine_versions_and_default_database_metadata_not_atomic_snapshot'
    if len(attempts) > 1:
        journal.append('retry_validation_finished', {'status': report['status'],
                                                     'attempts': len(attempts)})
    return report

def render_report(report):
    """Informe autocontenido, sin JavaScript, fuentes remotas ni peticiones web."""
    esc = lambda value: html.escape(str(value), quote=True)
    rows = ''.join('<tr>' + ''.join('<td>' + esc(value) + '</td>' for value in (
        case['case'], case['expected'], case['scan']['status'], case['verdict'],
        case['scan'].get('signature', ''), case['scan'].get('detail', ''))) + '</tr>'
        for case in report.get('cases', []))
    return '''<!doctype html><html lang="es"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>IMMUNE · Plan maestro · Paso 1</title>
<style>body{font:17px system-ui;max-width:1100px;margin:40px auto;padding:0 20px;background:#101925;color:#e6edf5}
h1{color:#7ee0cf}td,th{padding:12px;text-align:left;border-bottom:1px solid #526171}table{border-collapse:collapse;width:100%}
.scroll{overflow:auto}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#1c2939;padding:16px}a{color:#7ee0cf}</style>
<h1>IMMUNE · Plan maestro · Paso 1</h1><p>Estado: <strong>''' + esc(report['status']) + '''</strong></p>
<p>Prueba fija EICAR + control benigno. Las muestras no se ejecutan.</p>
<div class="scroll"><table><thead><tr><th>Caso</th><th>Esperado</th><th>Motor</th><th>Veredicto</th><th>Firma</th><th>Detalle</th></tr></thead>
<tbody>''' + rows + '''</tbody></table></div><p>''' + esc(LIMITATION) + '''</p>
<p>Las bases se obtienen antes con FreshClam; el análisis no envía muestras a la nube.
Los metadatos de /var/lib/clamav son informativos, no una autenticación independiente de las bases.</p>
<p><a href="report.json">Informe JSON</a> · <a href="audit.jsonl">Auditoría local</a></p>
<details><summary>Evidencia completa</summary><pre>''' + esc(json.dumps(report, ensure_ascii=False, indent=2)) + '</pre></details></html>'


def write_private(path, text):
    # Se escriben solo archivos nuevos dentro de la carpeta privada de esta corrida.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as handle:
        handle.write(text)
        handle.flush()
        os.fsync(handle.fileno())


def run_validation(parent):
    parent = Path(parent)
    parent.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix='clamav-', dir=parent)).resolve()
    journal = Journal(folder / 'audit.jsonl')
    # Única ruta del CLI: motor real. No hay modo simulado que pueda pasar por real.
    report = evaluate(ClamAVScanner(), journal)
    report['implementation_sha256'] = {
        name: hashlib.sha256((Path(__file__).parent / name).read_bytes()).hexdigest()
        for name in ('clamav.py', 'clamav_validation.py')
    }
    report['audit_sha256'] = hashlib.sha256(journal.path.read_bytes()).hexdigest()
    write_private(folder / 'report.json', json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    write_private(folder / 'report.html', render_report(report))
    return report, folder
