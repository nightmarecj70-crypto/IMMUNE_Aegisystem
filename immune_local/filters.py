"""Filtros interpretables de texto, DOM estático y código Python; no ejecutan entradas."""
import ast
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
from .storage import digest, host_key

class Forms(HTMLParser):
    def __init__(self, url):
        super().__init__(convert_charrefs=True)
        self.url = url
        self.current = None
        self.findings = []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'form':
            self.current = urljoin(self.url, attrs.get('action',''))
        if tag == 'input' and attrs.get('type','').lower() == 'password':
            action = self.current or self.url
            if urlsplit(action).scheme != 'https':
                self.findings.append('password_over_plaintext_or_non_http')
            try:
                if host_key(action) != host_key(self.url):
                    self.findings.append('password_cross_origin')
            except ValueError:
                self.findings.append('invalid_form_destination')
    def handle_endtag(self, tag):
        if tag == 'form':
            self.current = None

def inspect(data, kind, url='', store=None):
    sha = digest(data)
    text = data.decode('utf-8','replace')
    low = text.casefold()
    signals = []
    hash_source = None
    if store:
        row = store.db.execute('SELECT source FROM signatures WHERE sha256=?', (sha,)).fetchone()
        hash_source = row[0] if row else None
    patterns = {
        'password_request': ('envíame tu contraseña','enviame tu contraseña','send me your password'),
        'verification_code_request': ('envíame tu código','enviame tu codigo','send your verification code'),
        'account_pressure': ('cuenta será suspendida','account will be suspended'),
    }
    for code, phrases in patterns.items():
        if any(phrase in low for phrase in phrases):
            signals.append(code)
    trust = None
    if url:
        parsed = urlsplit(url)
        if parsed.scheme != 'https':
            signals.append('plaintext_or_unsupported_url')
        if parsed.username or parsed.password:
            signals.append('url_userinfo')
        try:
            trust = store.trusted(url) if store else None
        except ValueError:
            signals.append('invalid_origin')
    if kind == 'html':
        parser = Forms(url or 'https://example.invalid/')
        parser.feed(text)
        signals.extend(parser.findings)
    if kind == 'code':
        try:
            tree = ast.parse(text)
            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    name = node.func.id if isinstance(node.func, ast.Name) else node.func.attr if isinstance(node.func, ast.Attribute) else ''
                    if name in ('eval','exec'):
                        signals.append('dynamic_code_execution')
                    if name in ('run','Popen','call','check_output') and any(k.arg=='shell' and isinstance(k.value,ast.Constant) and k.value.value is True for k in node.keywords):
                        signals.append('shell_true_review')
        except (SyntaxError, ValueError, RecursionError):
            signals.append('python_parse_incomplete')
    if trust and trust['fingerprint'] and trust['fingerprint'] != sha:
        signals.append('approved_content_changed')
    signals = sorted(set(signals))
    decision = 'hash_match' if hash_source else 'review' if signals else 'unknown'
    return {'decision':decision, 'sha256':sha, 'signal_codes':signals, 'hash_source':hash_source,
            'trusted_origin':bool(trust), 'repeat_prompt_suppressed':bool(trust) and not signals and not hash_source,
            'scope':'static_snapshot_only', 'zero_day_confirmed':False,
            'detail':'Patrones de revisión; no prueban intención ni vulnerabilidad explotable.'}
