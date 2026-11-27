"""AST secuencial sobre ventanas: no ejecutar ni importar el código revisado."""
import json
from pathlib import Path
import time
from .chunking import iter_chunks
from .code_structure import analyze_structure

LIMITATION=('AST local limitado a cada ventana: cortes, importaciones y alias entre fragmentos '
            'pueden causar omisiones o falsas señales. Señales no equivalen a malware ni zero-days. '
            'No se correlacionan ni deduplican operaciones; no se ejecutan muestras ni el SLM.')


def operation_location(chunk, operation):
    # El AST cuenta columnas en bytes UTF-8; conservar offsets absolutos exactos.
    lines=chunk.text.encode('utf-8').splitlines(keepends=True)
    def offset(line,column):
        if type(line) is not int or type(column) is not int or not 1<=line<=len(lines):
            raise ValueError('Ubicación AST inválida.')
        if not 0<=column<=len(lines[line-1]):raise ValueError('Columna AST inválida.')
        return chunk.start_byte+sum(len(x) for x in lines[:line-1])+column
    return {'code':operation['code'],
            'start_line':chunk.start_line+operation['line']-1,
            'end_line':chunk.start_line+operation['end_line']-1,
            'start_byte':offset(operation['line'],operation['col']),
            'end_byte':offset(operation['end_line'],operation['end_col'])}


def analyze_batch(paths, output, cancel=lambda:False, window_bytes=8192,
                  overlap_bytes=512, max_chunks=2000, pause_seconds=0.01,
                  max_output_bytes=4*1024*1024):
    """Escribir JSONL por ventana sin acumular textos ni resultados en RAM.

    El consumidor debe revisar files[].status: los registros de un archivo
    incompleto son provisionales y no constituyen una lectura aceptada.
    """
    if not 1<=len(paths)<=32:raise ValueError('Selecciona de 1 a 32 archivos explícitos.')
    if type(window_bytes) is not int or not 64<=window_bytes<=12000:
        raise ValueError('Ventanas AST: 64..12000 bytes.')
    if type(overlap_bytes) is not int or not 0<=overlap_bytes<=window_bytes//4:
        raise ValueError('Solapamiento inválido.')
    if type(max_chunks) is not int or not 1<=max_chunks<=20000:
        raise ValueError('Presupuesto de fragmentos inválido.')
    if not 0<=pause_seconds<=1:raise ValueError('Pausa: 0..1 segundos.')
    if type(max_output_bytes) is not int or not 1024<=max_output_bytes<=8*1024*1024:
        raise ValueError('Presupuesto de informe inválido.')
    summary={'stage':'master_step_07_static_batch','status':'running','files':[],
             'chunks':0,'windows_with_signal':0,'partial_windows':0,'parse_error_windows':0,
             'samples_executed':False,'slm_run':False,'active_rules_changed':False,
             'zero_day_confirmed':False,'safe':None,'limitation':LIMITATION}
    written=0;start=time.monotonic()
    for file_index,path in enumerate(paths):
        item={'file_index':file_index,'status':'running','chunks':0}
        summary['files'].append(item)
        try:
            for chunk in iter_chunks(path,window_bytes,overlap_bytes,max_chunks=max_chunks):
                if cancel():
                    item['status']='cancelled';summary['status']='cancelled';break
                if summary['chunks']>=max_chunks:raise ValueError('Presupuesto global de fragmentos agotado.')
                structure=analyze_structure(chunk.text)
                limits=list(structure['limitations'])
                if chunk.start_byte!=0 or chunk.boundary!='end':
                    limits.append('cross_chunk_context_not_resolved')
                record={'file_index':file_index,'chunk':chunk.metadata(),
                        'ast_status':structure['status'],'limitations':sorted(set(limits)),
                        'operations':[operation_location(chunk,op) for op in structure['operations']],
                        'safe':None}
                encoded=json.dumps(record,ensure_ascii=True)+'\n'
                size=len(encoded.encode('utf-8'))
                if written+size>max_output_bytes:raise ValueError('Presupuesto de informe agotado.')
                output.write(encoded);output.flush();written+=size
                summary['chunks']+=1;item['chunks']+=1
                summary['windows_with_signal']+=bool(record['operations'])
                summary['partial_windows']+=bool(limits)
                summary['parse_error_windows']+='python_parse_error' in limits
                if pause_seconds:time.sleep(pause_seconds)
            else:
                item['status']='completed'
        except (OSError,ValueError,RecursionError) as exc:
            item['status']='incomplete';item['error']=type(exc).__name__
            # No registrar mensajes que pudieran contener rutas o texto privado.
            summary['status']='completed_with_errors'
        if summary['status']=='cancelled':break
    if summary['status']=='running':summary['status']='completed'
    summary['elapsed_seconds']=round(time.monotonic()-start,4)
    summary['report_bytes']=written
    summary['coverage_complete']=False
    return summary
