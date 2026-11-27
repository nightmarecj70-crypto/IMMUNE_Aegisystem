#!/usr/bin/env python3
"""Medir memoria en auxiliares Linux acotados; nunca ejecutar las muestras."""
import argparse
import html
import json
from pathlib import Path
import tempfile
from immune_local.batch_memory import evaluate_memory, memory_worker
from immune_local.batch_stress import validate_options
from immune_local.local_setup import safe_directory


def main():
    parser = argparse.ArgumentParser(description='Paso 12: pico RSS del AST bajo dos límites virtuales.')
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
        return memory_worker(safe_directory(args.job))
    try:
        validate_options(args.files, args.file_bytes, args.runs, args.timeout_seconds)
        args.reports.mkdir(parents=True, exist_ok=True)
        folder = Path(tempfile.mkdtemp(prefix='memory-master12-', dir=args.reports.resolve()))
        print('Dos auxiliares consecutivos; las muestras son texto ficticio. Espera el informe.', flush=True)
        result = evaluate_memory(folder, Path(__file__).resolve(), args.files, args.file_bytes, args.runs, args.timeout_seconds)
        (folder / 'report.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        (folder / 'report.html').write_text('<!doctype html><meta charset="utf-8"><title>IMMUNE Paso 12</title>'
            '<h1>IMMUNE · Paso 12 · Memoria por lotes</h1><p>RSS medido y límite virtual son magnitudes distintas. '
            'completed no certifica protección, ausencia de fugas ni compatibilidad con un dispositivo completo.</p><pre>'
            + html.escape(json.dumps(result, ensure_ascii=False, indent=2)) + '</pre>', encoding='utf-8')
        print(json.dumps(result, indent=2, ensure_ascii=False))
        print('Informe visual:', folder / 'report.html'); print('Evidencia:', folder / 'report.json')
        return 0 if result['status'] == 'completed' else 1
    except (OSError, ValueError) as exc:
        print('ERROR:', str(exc)); return 1

if __name__ == '__main__': raise SystemExit(main())
