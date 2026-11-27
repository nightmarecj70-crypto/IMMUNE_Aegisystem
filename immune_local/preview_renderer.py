"""Extraer texto de HTML como datos; no es un navegador ni ejecuta JavaScript."""
import base64
from html.parser import HTMLParser
import json

MAX_HTML_BYTES = 16384
MAX_PREVIEW_CHARS = 1000


class TextPreview(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hidden_tag = None; self.hidden_depth = 0
        self.parts = []; self.characters = 0; self.truncated = False
        self.links = 0; self.forms = 0

    def handle_starttag(self, tag, attrs):
        if self.hidden_tag:
            if tag == self.hidden_tag: self.hidden_depth += 1
            return
        if tag in ('script', 'style', 'iframe', 'object', 'embed', 'template', 'noscript'):
            # embed es vacío: no ocultar todo lo que viene después de él.
            if tag != 'embed': self.hidden_tag = tag; self.hidden_depth = 1
            return
        if tag == 'a': self.links += 1
        if tag == 'form': self.forms += 1
        if tag in ('p', 'div', 'br', 'h1', 'h2', 'li', 'label'): self.handle_data('\n')

    def handle_startendtag(self, tag, attrs):
        # Un elemento autocerrado no debe dejar el extractor en estado oculto.
        if tag not in ('script', 'style', 'iframe', 'object', 'embed', 'template', 'noscript'):
            self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if tag == self.hidden_tag:
            self.hidden_depth -= 1
            if self.hidden_depth == 0: self.hidden_tag = None

    def handle_data(self, data):
        if self.hidden_tag: return
        available = MAX_PREVIEW_CHARS - self.characters
        if len(data) > available: self.truncated = True
        kept = data[:available]
        self.parts.append(kept); self.characters += len(kept)


def render_preview(raw):
    if not isinstance(raw, bytes) or len(raw) > MAX_HTML_BYTES: raise ValueError('HTML: hasta 16 KiB.')
    parser = TextPreview(); parser.feed(raw.decode('utf-8', 'strict')); parser.close()
    return {'preview_text': ''.join(parser.parts), 'truncated': parser.truncated,
            'links_count': parser.links, 'forms_count': parser.forms,
            'page_code_executed': False, 'network_page_requested': False,
            'forms_submitted': False, 'downloads_started': False}
