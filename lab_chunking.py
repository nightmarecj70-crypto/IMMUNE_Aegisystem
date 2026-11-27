#!/usr/bin/env python3
"""Demostración y manifiesto de fragmentación; ningún fragmento se ejecuta."""
import argparse
import html
import json
from pathlib import Path
import tempfile
from immune_local.chunking import iter_chunks


def main():
    parser=argparse.ArgumentParser(description='Paso 6: fragmentación local UTF-8 sin ejecución.')
    parser.add_argument('--file',type=Path)
    parser.add_argument('--window-bytes',type=int,default=8192)
    parser.add_argument('--overlap-bytes',type=int,default=512)
    parser.add_argument('--reports',type=Path,default=Path('reports'))
    args=parser.parse_args()
    args.reports.mkdir(parents=True,exist_ok=True)
    folder=Path(tempfile.mkdtemp(prefix='chunking-',dir=args.reports))
    source=args.file
    if source is None:
        # Crear solo una muestra propia y benigna, dentro del laboratorio privado.
        source=folder/'demo.txt'
        with source.open('w',encoding='utf-8') as target:
            for index in range(10000):
                target.write(f'# Línea ficticia {index}: aritmética y documentación.\n')
    report={'stage':'master_step_06_chunking','status':'incomplete','chunks':0,
            'max_chunk_bytes':0,'window_bytes':args.window_bytes,'overlap_bytes':args.overlap_bytes,
            'text_stored_in_manifest':False,'samples_executed':False,'slm_run':False,
            'active_rules_changed':False,'zero_day_confirmed':False,
            'limitation':'Ventanas de texto UTF-8, sin contexto semántico garantizado. No analiza vulnerabilidades. '
                         'Cambios ordinarios detectados al finalizar; no instantánea atómica ni medición de RAM.'}
    try:
        with (folder/'chunks.jsonl').open('x',encoding='utf-8') as output:
            for chunk in iter_chunks(source,args.window_bytes,args.overlap_bytes):
                metadata=chunk.metadata()
                output.write(json.dumps(metadata,ensure_ascii=True)+'\n')
                report['chunks']+=1
                report['max_chunk_bytes']=max(report['max_chunk_bytes'],metadata['bytes'])
        report['status']='completed'
    except (OSError,ValueError) as exc:
        report['error']=str(exc)
        report['partial_manifest_usable']=False
    (folder/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    (folder/'report.html').write_text('<!doctype html><meta charset="utf-8"><title>IMMUNE Paso 6</title>'
        '<h1>IMMUNE · Paso 6 · Fragmentación</h1><pre>'+html.escape(json.dumps(report,indent=2,ensure_ascii=False))+
        '</pre><p>El manifiesto contiene ubicaciones y huellas, no el texto.</p>',encoding='utf-8')
    print(json.dumps(report,indent=2,ensure_ascii=False))
    print('Informe visual:',folder/'report.html')
    print('Manifiesto:',folder/'chunks.jsonl')
    if report['status']=='completed':
        print('VERIFICADO: lectura fragmentada completada; sin análisis ni ejecución de muestras.')
    return 0 if report['status']=='completed' else 1

if __name__=='__main__':raise SystemExit(main())
