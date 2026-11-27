#!/usr/bin/env python3
"""Elección explícita por terminal y reporte inerte de la revisión aislada."""
import argparse
import html
import json
from pathlib import Path
import tempfile
from immune_local.social_review import read_html, assess_request, review_request


def write_report(folder, report):
    (folder / 'report.json').write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    # El informe nunca inserta el HTML original. Texto y advertencias se escapan.
    (folder / 'report.html').write_text('<!doctype html><meta charset="utf-8">'
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; base-uri \'none\'; form-action \'none\'">'
        '<title>IMMUNE Paso 15</title><h1>IMMUNE · Paso 15 · Revisar solicitud</h1>'
        '<p>Continuación limitada a texto de una copia aislada. Ningún sitio está aprobado por esta vista.</p><pre>'
        + html.escape(json.dumps(report, indent=2, ensure_ascii=False)) + '</pre>', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description='Paso 15: alerta sobre HTML local y vista textual aislada optativa.')
    parser.add_argument('--file', type=Path, default=Path('examples/social_suspicious_paso15.html'))
    parser.add_argument('--url', default='https://school.example.invalid/')
    parser.add_argument('--choice', choices=['cancel', 'isolate'], default='cancel')
    parser.add_argument('--sha256')
    parser.add_argument('--acknowledge-warning', action='store_true')
    parser.add_argument('--execute-benign', action='store_true')
    parser.add_argument('--interactive', action='store_true')
    parser.add_argument('--reports', type=Path, default=Path('reports'))
    args = parser.parse_args()
    try:
        first = assess_request(read_html(args.file), args.url)
        print(first['message'])
        for message in first['warnings']: print('- ' + message)
        print('SHA-256 del HTML:', first['html_sha256'])
        print('Opciones: cancelar o leer una copia como texto aislado. No abre el sitio ni envía formularios.')
        choice = args.choice; sha = args.sha256; consent = args.acknowledge_warning
        if args.interactive:
            try: selected = input('Escribe AISLAR para la vista textual; Enter cancela: ').strip()
            except EOFError: selected = ''
            choice = 'isolate' if selected == 'AISLAR' else 'cancel'
            consent = selected == 'AISLAR'; sha = first['html_sha256']
        report = review_request(args.file, args.url, choice, sha, consent, args.execute_benign)
        args.reports.mkdir(parents=True, exist_ok=True)
        folder = Path(tempfile.mkdtemp(prefix='social-master15-', dir=args.reports.resolve()))
        write_report(folder, report)
        print(json.dumps(report, indent=2, ensure_ascii=False))
        print('Informe visual:', folder / 'report.html'); print('Evidencia:', folder / 'report.json')
        return 0 if report['status'] in ('cancelled', 'isolated_preview_completed') else 1
    except (OSError, ValueError, UnicodeError) as exc:
        print('ERROR:', str(exc)); return 1

if __name__ == '__main__': raise SystemExit(main())
