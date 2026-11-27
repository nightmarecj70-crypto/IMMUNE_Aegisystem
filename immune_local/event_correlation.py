"""Correlación acotada de ubicaciones AST; no inferir flujo ni explotabilidad."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat

CODES={'dynamic_execution_review','pickle_deserialization_review',
       'shell_or_unknown_options_review','variable_command_review'}
LIMITATION=('Relaciones por cercanía de operaciones distintas del mismo archivo, en ventanas distintas. '
            'No demuestra flujo de datos, causalidad, intención, ejecución ni vulnerabilidad. '
            'Hashes locales no autentican el informe ni prueban que el archivo actual sea igual.')


def integer(value,low,high):
    if type(value) is not int or not low<=value<=high:raise ValueError('Entero fuera de cobertura.')
    return value


def unique_keys(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError('Clave JSON duplicada.')
        result[key]=value
    return result


def decode(raw):
    try:return json.loads(raw,object_pairs_hook=unique_keys)
    except (UnicodeError,RecursionError) as exc:raise ValueError('JSON inválido.') from exc


def stamp(info):
    return info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns


def open_input(path):
    path=Path(path).absolute()
    if any(p.is_symlink() for p in (path,*path.parents)):raise ValueError('Ruta con enlace no admitida.')
    descriptor=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    source=os.fdopen(descriptor,'rb')
    if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
        source.close();raise ValueError('Entrada debe ser un archivo regular.')
    return source


def correlate_job(folder,max_distance_bytes=4096,max_operations=5000,max_hypotheses=1000):
    integer(max_distance_bytes,0,65536);integer(max_operations,1,5000);integer(max_hypotheses,1,1000)
    folder=Path(folder).absolute();summary_path=folder/'result.json';events_path=folder/'windows.jsonl'
    with open_input(summary_path) as source:
        initial_summary=os.fstat(source.fileno());raw=source.read(131073)
        if len(raw)>131072:raise ValueError('Resumen demasiado grande.')
        summary=decode(raw)
    if not isinstance(summary,dict) or summary.get('stage')!='master_step_07_static_batch':
        raise ValueError('Se requiere un informe del motor de lotes.')
    if summary.get('status') not in ('completed','completed_with_errors'):
        raise ValueError('Trabajo pendiente, cancelado o incompleto: no correlacionar.')
    if summary.get('samples_executed') is not False or summary.get('slm_run') is not False:
        raise ValueError('Procedencia estática no reconocida.')
    files=summary.get('files')
    if not isinstance(files,list) or not 1<=len(files)<=32:raise ValueError('Lista de archivos inválida.')
    declared={};accepted=set()
    for index,item in enumerate(files):
        if not isinstance(item,dict) or item.get('file_index')!=index or type(item.get('file_index')) is not int:
            raise ValueError('Índices de archivos inválidos.')
        declared[index]=integer(item.get('chunks'),0,20000)
        if item.get('status')=='completed':accepted.add(index)
        elif item.get('status')!='incomplete':raise ValueError('Estado de archivo inválido.')
    counts={index:0 for index in declared};unique={};duplicates=0;excluded=0;digest=hashlib.sha256();rows=0
    with open_input(events_path) as source:
        initial_events=os.fstat(source.fileno());size=0;last_file=-1;last_offset={}
        while True:
            line=source.readline(65537)
            if not line:break
            size+=len(line);digest.update(line)
            if len(line)>65536 or size>4*1024*1024:raise ValueError('Manifiesto supera el presupuesto.')
            row=decode(line)
            if not isinstance(row,dict):raise ValueError('Registro inválido.')
            file_index=integer(row.get('file_index'),0,len(files)-1)
            if file_index<last_file:raise ValueError('Archivos fuera de orden.')
            last_file=file_index
            chunk=row.get('chunk');operations=row.get('operations');limits=row.get('limitations')
            if not isinstance(chunk,dict) or not isinstance(operations,list) or not isinstance(limits,list):
                raise ValueError('Ventana inválida.')
            if len(limits)>32 or any(not isinstance(x,str) or len(x)>100 for x in limits):
                raise ValueError('Límites declarados inválidos.')
            if integer(chunk.get('index'),0,20000)!=counts[file_index]:raise ValueError('Secuencia de ventanas inválida.')
            start=integer(chunk.get('start_byte'),0,64*1024*1024)
            end=integer(chunk.get('end_byte'),start+1,start+12000)
            if file_index in last_offset and start<=last_offset[file_index]:raise ValueError('Offsets no progresan.')
            last_offset[file_index]=start
            if chunk.get('bytes')!=end-start or not isinstance(chunk.get('sha256'),str) or not re.fullmatch('[0-9a-f]{64}',chunk['sha256']):
                raise ValueError('Metadatos de ventana inválidos.')
            line_start=integer(chunk.get('start_line'),1,64000000)
            line_end=integer(chunk.get('end_line'),line_start,64000000)
            if row.get('ast_status') not in ('review','incomplete','no_supported_signal') or row.get('safe') is not None:
                raise ValueError('Estado AST inválido.')
            if len(operations)>2000:raise ValueError('Demasiadas operaciones en una ventana.')
            counts[file_index]+=1;rows+=1
            for operation in operations:
                if not isinstance(operation,dict) or set(operation)!={'code','start_line','end_line','start_byte','end_byte'}:
                    raise ValueError('Operación inválida.')
                code=operation['code']
                if not isinstance(code,str) or code not in CODES:raise ValueError('Código de operación fuera de cobertura.')
                a=integer(operation['start_byte'],start,end-1);b=integer(operation['end_byte'],a+1,end)
                integer(operation['start_line'],line_start,line_end)
                integer(operation['end_line'],operation['start_line'],line_end)
                if file_index not in accepted:excluded+=1;continue
                key=(file_index,code,a,b)
                if key in unique:
                    if any(unique[key][field]!=operation[field] for field in ('start_line','end_line')):
                        raise ValueError('Ubicaciones duplicadas contradictorias.')
                    duplicates+=1
                    unique[key]['partial_context']=unique[key]['partial_context'] or bool(limits)
                    continue
                if len(unique)>=max_operations:raise ValueError('Presupuesto de operaciones agotado; no resultado parcial.')
                unique[key]={'file_index':file_index,**operation,'first_chunk_index':chunk['index'],
                             'partial_context':bool(limits)}
        if stamp(initial_events)!=stamp(os.fstat(source.fileno())) or stamp(initial_events)!=stamp(events_path.stat()):
            raise ValueError('Manifiesto cambió durante la lectura.')
    total=integer(summary.get('chunks'),0,20000)
    if counts!=declared or sum(counts.values())!=total:
        raise ValueError('Recuentos del manifiesto y resumen no coinciden.')
    if stamp(initial_summary)!=stamp(summary_path.stat()):raise ValueError('Resumen cambió durante la lectura.')
    # Ordenar solo metadatos acotados; no cargar código ni pesos del modelo.
    ordered=sorted(unique.values(),key=lambda x:(x['file_index'],x['start_byte'],x['end_byte'],x['code']))
    hypotheses=[]
    for index,right in enumerate(ordered):
        for previous in range(index-1,-1,-1):
            left=ordered[previous]
            if left['file_index']!=right['file_index']:break
            # Distancia entre inicios: simple, reproducible y explícita.
            distance=right['start_byte']-left['start_byte']
            if distance>max_distance_bytes:break
            if left['code']==right['code'] or left['first_chunk_index']==right['first_chunk_index']:continue
            if len(hypotheses)>=max_hypotheses:raise ValueError('Presupuesto de hipótesis agotado; no resultado parcial.')
            hypotheses.append({'kind':'cross_chunk_proximity_review','file_index':right['file_index'],
                'distance_start_bytes':distance,'evidence':[left,right],
                'validation':'unverified_hypothesis','data_flow_validated':False,
                'partial_context':left['partial_context'] or right['partial_context']})
    return {'stage':'master_step_09_event_correlation','status':'completed',
            'rows_checked':rows,'unique_operations':len(ordered),'duplicate_operations_removed':duplicates,
            'excluded_operations_from_incomplete_files':excluded,'hypotheses_count':len(hypotheses),
            'hypotheses':hypotheses,'max_distance_start_bytes':max_distance_bytes,
            'provenance':{'summary_sha256':hashlib.sha256(raw).hexdigest(),'windows_sha256':digest.hexdigest()},
            'samples_executed':False,'slm_run':False,'active_rules_changed':False,
            'zero_day_confirmed':False,'safe':None,'limitation':LIMITATION}
