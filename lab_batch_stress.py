#!/usr/bin/env python3
"""Laboratorio acotado de carga: solo archivos ficticios recién creados."""
import argparse
import html
import json
from pathlib import Path
import tempfile
from immune_local.batch_stress import run_stress, worker, validate_options
from immune_local.local_setup import safe_directory


def main():
    parser = argparse.ArgumentParser(description='Paso 11: carga sintética del AST, sin ejecutar muestras.')
    parser.add_argument('action', nargs='?', choices=['run', '_worker'], default='run')
    parser.add_argument('--job', type=Path)
    parser.add_argument('--files', type=int, default=16)
    parser.add_argument('--file-bytes', type=int, default=131072)
    parser.add_argument('--runs', type=int, default=3)
    parser.add_argument('--timeout-seconds', type=int, default=90)
    parser.add_argument('--reports', type=Path, default=Path('reports'))
    args = parser.parse_args()
    if args.action == '_worker':
        if args.job is None: parser.error('Falta --job.')
        # El auxiliar admite únicamente una carpeta privada del mismo usuario.
        return worker(safe_directory(args.job))
    try:
        validate_options(args.files, args.file_bytes, args.runs, args.timeout_seconds)
        args.reports.mkdir(parents=True, exist_ok=True)
        folder = Path(tempfile.mkdtemp(prefix='stress-master11-', dir=args.reports.resolve()))
        print('Carga: %d archivos, %.2f MiB, %d repeticiones. Plazo total: %d s.' %
              (args.files, args.files * args.file_bytes / 1048576, args.runs, args.timeout_seconds), flush=True)
        print('Analizando en un auxiliar limitado; espera el resultado. Las muestras no se ejecutan.', flush=True)
        report = run_stress(folder, Path(__file__).resolve(), args.files, args.file_bytes, args.runs, args.timeout_seconds)
        (folder / 'report.json').write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
        (folder / 'report.html').write_text('<!doctype html><meta charset="utf-8"><title>IMMUNE Paso 11</title>'
            '<h1>IMMUNE · Paso 11 · Carga por lotes</h1><p>completed describe finalización y contabilidad; no protección aprobada.</p><pre>'
            + html.escape(json.dumps(report, indent=2, ensure_ascii=False)) + '</pre>', encoding='utf-8')
        print(json.dumps(report, indent=2, ensure_ascii=False))
        print('Informe visual:', folder / 'report.html')
        print('Evidencia:', folder / 'report.json')
        return 0 if report['status'] == 'completed' else 1
    except (OSError, ValueError) as exc:
        print('ERROR:', str(exc)); return 1

if __name__ == '__main__': raise SystemExit(main())
