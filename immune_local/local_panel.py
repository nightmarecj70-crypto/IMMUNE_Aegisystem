"""Panel de lectura local: no inicia motores, ejecuta muestras ni modifica políticas."""
import hmac
import json
import os
from pathlib import Path
import secrets
import stat
from http.server import BaseHTTPRequestHandler, HTTPServer
from .platform_audit import environment

MAX_REPORT_BYTES = 262144
MAX_ENTRIES = 2000
MAX_REPORTS = 20
PUBLIC_KEYS = ('stage', 'status', 'decision', 'case_count', 'cases', 'counts',
               'summary', 'samples_executed', 'slm_run', 'active_rules_changed',
               'zero_day_confirmed', 'protection_certified', 'limitation')


def report_root(path):
    path = Path(path).absolute()
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError('La carpeta de informes no debe contener enlaces simbólicos.')
    if not path.is_dir(): raise ValueError('No existe la carpeta de informes.')
    return path


def read_report(path):
    # Leer solo un archivo regular acotado; nunca abrir FIFO ni seguir enlaces.
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_REPORT_BYTES:
            raise ValueError('Informe fuera del límite de lectura.')
        raw = os.read(fd, MAX_REPORT_BYTES + 1)
    finally: os.close(fd)
    if len(raw) > MAX_REPORT_BYTES: raise ValueError('Informe demasiado grande.')
    data = json.loads(raw)
    if not isinstance(data, dict): raise ValueError('El informe debe ser un objeto JSON.')
    # No exponer citas, texto fuente, rutas de modelos ni inventario privado completo.
    return {key: data[key] for key in PUBLIC_KEYS if key in data}


def snapshot(root):
    root = report_root(root)
    stack = [(root, 0)]; candidates = []; entries = 0; errors = 0
    while stack and entries < MAX_ENTRIES:
        directory, depth = stack.pop()
        # Los directorios se vuelven a comprobar antes de entrar.
        if directory.is_symlink(): continue
        try:
            with os.scandir(directory) as iterator:
                for entry in iterator:
                    entries += 1
                    if entries > MAX_ENTRIES: break
                    if entry.is_symlink(): continue
                    if entry.is_dir(follow_symlinks=False) and depth < 6:
                        stack.append((Path(entry.path), depth + 1))
                    elif entry.name == 'report.json' and entry.is_file(follow_symlinks=False):
                        candidates.append((entry.stat(follow_symlinks=False).st_mtime_ns, Path(entry.path)))
        except OSError: errors += 1
    results = []
    for _, path in sorted(candidates, key=lambda item: item[0], reverse=True)[:MAX_REPORTS]:
        try:
            # Verificar ancestros de nuevo; el archivo final se abre con NOFOLLOW.
            if any(parent.is_symlink() for parent in path.parents): raise ValueError('Enlace detectado.')
            results.append({'report': str(path.relative_to(root)), 'evidence': read_report(path)})
        except (OSError, ValueError, UnicodeError): errors += 1
    return {'stage': 'master_step_22_readonly_panel', 'environment': environment(),
            'reports': results, 'read_errors': errors, 'entry_limit_reached': entries >= MAX_ENTRIES,
            'max_reports': MAX_REPORTS, 'read_only': True, 'engines_started': False,
            'protection_certified': False,
            'limitation': 'Informes locales no autenticados. Su estado histórico no demuestra protección actual. '
                          'No vigila navegación, no ejecuta SLM/ClamAV y no instala un demonio.'}

PAGE = '''<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>IMMUNE · Panel local</title><style>
body{background:#101820;color:#e8eff5;font:16px system-ui;margin:auto;padding:24px;max-width:1000px}
h1{color:#64dbc0}article{background:#1d2935;padding:16px;border-radius:10px;margin:16px 0}
input,button{font:inherit;padding:10px;margin:4px;border-radius:6px}pre{white-space:pre-wrap;overflow-wrap:anywhere}
small{color:#bfd0de}</style><h1>IMMUNE · Panel local</h1>
<p>Consulta del laboratorio. Un informe completado no significa protección aprobada.</p>
<label>Clave de esta sesión <input id="token" type="password" autocomplete="off"></label>
<button id="refresh">Consultar</button><p id="message" role="status">Copia la clave que aparece en tu terminal.</p>
<section id="view"></section><small>Solo lectura · Sin nube · Sin ejecutar muestras ni motores</small>
<script>
document.getElementById('refresh').onclick=async()=>{
 const message=document.getElementById('message');const view=document.getElementById('view');
 message.textContent='Consultando…';view.replaceChildren();
 try{const response=await fetch('/api/status',{headers:{'X-Immune-Token':document.getElementById('token').value}});
 if(!response.ok)throw new Error(response.status===401?'Clave incorrecta.':'No se pudo consultar.');
 const data=await response.json();
 const card=(title,value)=>{const node=document.createElement('article');const h=document.createElement('h2');
 h.textContent=title;const pre=document.createElement('pre');pre.textContent=JSON.stringify(value,null,2);
 node.append(h,pre);view.append(node);};
 card('Entorno y límites',{environment:data.environment,read_only:data.read_only,read_errors:data.read_errors,
 entry_limit_reached:data.entry_limit_reached,limitation:data.limitation});
 data.reports.forEach(row=>card(row.report,row.evidence));
 message.textContent=data.reports.length?'Informes consultados: '+data.reports.length:'No hay report.json en esta carpeta.';
 }catch(error){message.textContent=error.message;}
};</script></html>'''


def create_server(root, port=8766, token=None):
    root = report_root(root)
    token = secrets.token_urlsafe(32) if token is None else token
    if not isinstance(token, str) or len(token) < 32: raise ValueError('Clave de sesión insuficiente.')
    class Handler(BaseHTTPRequestHandler):
        # No registrar claves, cabeceras ni solicitudes en disco.
        def log_message(self, *args): pass
        def setup(self):
            super().setup(); self.connection.settimeout(2)
        def reply(self, code, body, content_type='application/json; charset=utf-8'):
            raw = body.encode('utf-8')
            self.send_response(code)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(raw)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Content-Security-Policy', "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.end_headers(); self.wfile.write(raw)
        def do_GET(self):
            expected = '127.0.0.1:' + str(self.server.server_port)
            if self.headers.get('Host') != expected:
                return self.reply(403, '{"error":"Host no admitido"}')
            origin = self.headers.get('Origin')
            if origin is not None and origin != 'http://' + expected:
                return self.reply(403, '{"error":"Origen no admitido"}')
            if self.path == '/': return self.reply(200, PAGE, 'text/html; charset=utf-8')
            if self.path != '/api/status': return self.reply(404, '{"error":"Ruta no disponible"}')
            supplied = self.headers.get('X-Immune-Token', '')
            if not hmac.compare_digest(supplied.encode(), token.encode()):
                return self.reply(401, '{"error":"Clave requerida"}')
            try: return self.reply(200, json.dumps(snapshot(root), ensure_ascii=False))
            except (OSError, ValueError): return self.reply(503, '{"error":"Informes no disponibles"}')
        def do_POST(self): return self.reply(405, '{"error":"Solo lectura"}')
    # Un solo servidor local: no ofrecer configuración para escuchar en toda la red.
    server = HTTPServer(('127.0.0.1', port), Handler)
    return server, token
