"""Advertencia y consentimiento para revisión textual aislada de una copia HTML."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile
from .filters import inspect
from .storage import host_key
from .sandbox_trace import execute_traced
from .preview_renderer import MAX_HTML_BYTES, MAX_PREVIEW_CHARS

MESSAGES = {
 'password_request': 'El texto pide enviar una contraseña. Confirma la solicitud por un canal conocido.',
 'verification_code_request': 'El texto pide un código de verificación. No lo compartas para autorizar a otra persona.',
 'account_pressure': 'El texto usa presión sobre la cuenta. La urgencia no acredita legitimidad.',
 'password_cross_origin': 'Según este HTML, el formulario de contraseña apunta a otro origen.',
 'password_over_plaintext_or_non_http': 'Según este HTML, la contraseña podría enviarse sin HTTPS o por un esquema no admitido.',
 'plaintext_or_unsupported_url': 'El origen declarado no usa HTTPS.',
 'invalid_form_destination': 'No se pudo interpretar el destino del formulario.',
 'invalid_origin': 'No se pudo interpretar el origen.',
 'url_userinfo': 'La URL contiene información de usuario que puede confundir el destino.'
}


def read_html(path):
    path = Path(path).absolute()
    if any(p.is_symlink() for p in (path, *path.parents)): raise ValueError('No se admiten enlaces simbólicos.')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_HTML_BYTES:
            raise ValueError('Selecciona un HTML regular de hasta 16 KiB.')
        with os.fdopen(fd, 'rb', closefd=False) as source: raw = source.read(MAX_HTML_BYTES + 1)
        after = os.fstat(fd); current = path.stat()
        stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        if len(raw) > MAX_HTML_BYTES or stamp(before) != stamp(after) or stamp(after) != stamp(current):
            raise ValueError('El HTML cambió durante la lectura.')
        raw.decode('utf-8', 'strict')
        return raw
    finally: os.close(fd)


def assess_request(raw, url):
    if not isinstance(url, str) or len(url.encode('utf-8')) > 512:
        raise ValueError('URL declarada: máximo 512 bytes.')
    origin = host_key(url)  # URL HTTP(S) interpretable; nunca se consulta por red.
    if not isinstance(raw, bytes) or len(raw) > MAX_HTML_BYTES: raise ValueError('HTML fuera de presupuesto.')
    analysis = inspect(raw, 'html', url=url)
    signals = analysis['signal_codes']
    return {'stage': 'master_step_15_social_review', 'status': 'awaiting_choice',
            'html_sha256': hashlib.sha256(raw).hexdigest(), 'declared_origin': origin,
            'source_origin_authenticated': False, 'signal_codes': signals,
            'warnings': [MESSAGES.get(s, 'Señal que requiere revisión: ' + s) for s in signals],
            'assessment': 'review' if signals else 'unknown',
            'message': ('Hay señales que requieren revisión; no acreditan fraude.' if signals else
                        'No se encontraron las señales soportadas; la página sigue sin verificar.'),
            'continuation_scope': 'isolated_offline_text_preview_only',
            'actual_web_navigation_available': False, 'original_page_code_executed': False,
            'network_page_requested': False, 'forms_submitted': False, 'downloads_started': False,
            'trust_auto_added': False, 'active_rules_changed': False, 'zero_day_confirmed': False,
            'safe': None, 'limitation': 'HTML estático aportado por el usuario, URL declarada sin autenticar. '
            'Reglas textuales/DOM existentes, con omisiones y falsas alarmas posibles. '
            'Continuar solo permite leer texto aislado; no navegar, ejecutar la página ni enviar datos.'}


def preview_program(raw):
    # Codificar datos en Base64: ningún fragmento del HTML se transforma en código Python.
    trusted = Path(__file__).with_name('preview_renderer.py').read_text(encoding='utf-8')
    encoded = base64.b64encode(raw).decode('ascii')
    program = trusted + '\nprint(json.dumps(render_preview(base64.b64decode(' + json.dumps(encoded) + ')), ensure_ascii=False))\n'
    if len(program.encode('utf-8')) > 65536: raise ValueError('Visor fuera del presupuesto del sandbox.')
    return program.encode('utf-8')


def valid_preview(value):
    expected = {'preview_text', 'truncated', 'links_count', 'forms_count', 'page_code_executed',
                'network_page_requested', 'forms_submitted', 'downloads_started'}
    if not isinstance(value, dict) or set(value) != expected: return False
    if not isinstance(value['preview_text'], str) or len(value['preview_text']) > MAX_PREVIEW_CHARS: return False
    if type(value['truncated']) is not bool: return False
    if any(type(value[k]) is not int or not 0 <= value[k] <= MAX_HTML_BYTES for k in ('links_count', 'forms_count')): return False
    return all(value[k] is False for k in ('page_code_executed', 'network_page_requested', 'forms_submitted', 'downloads_started'))


def isolated_preview(raw):
    program = preview_program(raw)
    with tempfile.TemporaryDirectory(prefix='immune-offline-preview-') as folder:
        script = Path(folder) / 'viewer.py'; script.write_bytes(program); script.chmod(0o400)
        result = execute_traced(script, hashlib.sha256(program).hexdigest(), True)
    value = None
    if result.get('observation_completed'):
        try: value = json.loads(result.get('untrusted_sample_stdout', ''))
        except ValueError: pass
    # No presentar una vista si el monitor o el contrato de salida no se completó.
    forbidden = {'network_connect_attempt', 'process_creation_attempt', 'native_execution_attempt'}
    events = result.get('trace', {}).get('events', [])
    unexpected = any(e.get('operation') in forbidden or e.get('target_role') == 'protected_decoy' for e in events)
    complete = result.get('observation_completed') is True and valid_preview(value) and not unexpected
    return {'status': 'isolated_preview_completed' if complete else 'isolated_preview_unavailable',
            'preview': value if complete else None, 'execution': result,
            'html_rendered_as_active_page': False, 'unexpected_selected_activity': unexpected}


def review_request(path, url, choice='cancel', expected_sha256=None, acknowledged=False, authorized=False):
    if choice not in ('cancel', 'isolate'): raise ValueError('Elige cancel o isolate.')
    raw = read_html(path); report = assess_request(raw, url)
    report['user_choice'] = choice
    if choice == 'cancel':
        report['status'] = 'cancelled'; report['sandbox_attempted'] = False; return report
    if acknowledged is not True or authorized is not True:
        report['status'] = 'awaiting_consent'; report['sandbox_attempted'] = False; return report
    if not isinstance(expected_sha256, str) or not re.fullmatch('[0-9a-f]{64}', expected_sha256):
        raise ValueError('Continuar requiere SHA-256 del HTML revisado.')
    if expected_sha256 != report['html_sha256']: raise ValueError('El HTML cambió; revisa la advertencia de nuevo.')
    report['sandbox_attempted'] = True
    continued = isolated_preview(raw)
    report['status'] = continued['status']; report['isolated_review'] = continued
    # No suprimir próximas advertencias ni convertir la vista en aprobación de dominio.
    return report
