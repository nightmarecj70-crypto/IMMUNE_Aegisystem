"""Métricas Linux de los dos procesos propios; no inspeccionar procesos ajenos."""
import html
import json
import math
import os
from pathlib import Path
import statistics
import tempfile
from .clamav_validation import write_private

SOURCES = ['https://www.kernel.org/doc/html/latest/filesystems/proc.html',
           'https://www.kernel.org/doc/html/latest/hwmon/sysfs-interface.html']


def parse_stat(text, ticks_per_second):
    # comm puede contener espacios y paréntesis: el último ) cierra ese campo.
    fields=text[text.rfind(')')+2:].split()
    if ')' not in text or len(fields)<22 or ticks_per_second<=0:
        raise ValueError('stat incompleto o frecuencia inválida')
    ticks=int(fields[11])+int(fields[12])  # Campos 14 y 15 de /proc/PID/stat.
    if ticks<0:raise ValueError('Tiempo CPU negativo')
    return {'cpu_seconds':ticks/ticks_per_second,'start_ticks':int(fields[19])}


def parse_status(text):
    values={}
    for line in text.splitlines():
        key,sep,value=line.partition(':')
        if key in ('VmRSS','VmHWM') and sep:
            parts=value.split()
            if len(parts)!=2 or parts[1]!='kB':raise ValueError('Unidad RSS desconocida')
            amount=int(parts[0])
            if amount<0:raise ValueError('RSS negativo')
            values[key]=amount/1024  # kB Linux = KiB; salida en MiB.
    if 'VmRSS' not in values:raise ValueError('VmRSS no disponible')
    return {'rss_mib':values['VmRSS'],'hwm_mib':values.get('VmHWM')}


def process_sample(pid, proc=Path('/proc'), ticks_per_second=None):
    ticks_per_second=ticks_per_second or os.sysconf('SC_CLK_TCK')
    base=Path(proc)/str(pid)
    stat=parse_stat((base/'stat').read_text(),ticks_per_second)
    status=parse_status((base/'status').read_text())
    # Comprobar identidad otra vez después de leer RSS, sin confiar solo en el PID.
    if parse_stat((base/'stat').read_text(),ticks_per_second)['start_ticks']!=stat['start_ticks']:
        raise ValueError('La identidad del proceso cambió')
    return {**stat,**status}


def temperature_sample(sys_root=Path('/sys')):
    root=Path(sys_root)
    paths=sorted((root/'class/thermal').glob('thermal_zone*/temp'))
    paths+=sorted((root/'class/hwmon').glob('hwmon*/temp*_input'))
    readings=[];failures=0
    for path in paths[:64]:
        try:
            raw=path.read_text().strip()
            celsius=int(raw)/1000
            if not -40<=celsius<=150:raise ValueError('Fuera de rango de lectura')
            label_file=path.parent/('type' if path.name=='temp' else path.name.replace('_input','_label'))
            name_file=path.parent/'name'
            label=label_file.read_text().strip()[:80] if label_file.exists() else ''
            device=name_file.read_text().strip()[:80] if name_file.exists() else ''
            readings.append({'source':str(path.relative_to(root)), 'label':label,
                             'device':device,'celsius':celsius})
        except (OSError,ValueError):failures+=1
    return {'status':'available' if readings else 'unavailable','readings':readings,
            'failed_reads':failures,'truncated':len(paths)>64,
            'detail':'Sensores expuestos al Linux medido; no necesariamente temperatura de CPU ni del host de la VM.'
                     if readings else 'No se obtuvieron sensores legibles. No se mide la temperatura del host Windows.'}


def cpu_interval(previous,current,elapsed):
    if elapsed<=0:raise ValueError('Intervalo no positivo')
    if previous['start_ticks']!=current['start_ticks']:raise ValueError('Identidad cambiada')
    delta=current['cpu_seconds']-previous['cpu_seconds']
    if delta<0:raise ValueError('Contador CPU decreciente')
    return 100*delta/elapsed  # 100% significa un núcleo lógico ocupado.


def distribution(values):
    if not values:return {'samples':0,'median':None,'p95':None,'max':None}
    if any(not math.isfinite(v) or v<0 for v in values):raise ValueError('Métrica inválida')
    ordered=sorted(values)
    return {'samples':len(values),'median':round(statistics.median(values),4),
            'p95':round(ordered[max(0,math.ceil(.95*len(values))-1)],4),
            'max':round(max(values),4)}


def summarize(samples):
    groups={}
    for phase in ('idle','load'):
        rows=[r for r in samples if r['phase']==phase]
        group={'samples':len(rows)}
        for role in ('worker','monitor'):
            group[role+'_rss_mib']=distribution([r[role]['rss_mib'] for r in rows])
            group[role+'_rss_sampled_change_mib']=(round(rows[-1][role]['rss_mib']-rows[0][role]['rss_mib'],4) if rows else None)
            group[role+'_cpu_percent_one_core']=distribution([r[role+'_cpu_percent'] for r in rows
                                                              if r.get(role+'_cpu_percent') is not None])
            intervals=[r for r in rows if r.get(role+'_cpu_percent') is not None]
            wall=sum(r['interval_seconds'] for r in intervals)
            group[role+'_cpu_mean_percent_one_core']=(round(sum(r[role+'_cpu_percent']*r['interval_seconds']
                    for r in intervals)/wall,4) if wall else None)
            group[role+'_cpu_measured_wall_seconds']=round(wall,4)
        group['sum_rss_mib_not_unique']=distribution([r['worker']['rss_mib']+r['monitor']['rss_mib'] for r in rows])
        group['sensor_max_celsius']=max((item['celsius'] for r in rows for item in r['temperature']['readings']),default=None)
        groups[phase]=group
    return groups


def render_report(report):
    esc=lambda x:html.escape(str(x),quote=True)
    rows=[]
    for phase,data in report['summary'].items():
        values=(phase,data['samples'],data['worker_cpu_mean_percent_one_core'],
                data['worker_rss_mib']['max'],data['monitor_rss_mib']['max'],data['sensor_max_celsius'])
        rows.append('<tr>'+''.join('<td>'+esc('No disponible' if x is None else x)+'</td>' for x in values)+'</tr>')
    return ('<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" '
        'content="width=device-width,initial-scale=1"><title>IMMUNE · Recursos · Paso 4</title>'
        '<style>body{font:16px system-ui;max-width:1100px;margin:30px auto;padding:20px;background:#101925;'
        'color:#e8edf3}h1,a{color:#7bddd1}td,th{padding:12px;border:1px solid #405066}table{border-collapse:collapse}'
        'pre{white-space:pre-wrap;overflow-wrap:anywhere}.scroll{overflow:auto}</style>'
        '<h1>IMMUNE · Plan maestro · Paso 4</h1><p>Estado: '+esc(report['status'])+'</p><p>'+esc(report['limitation'])+
        '</p><p>CPU: 100% equivale a un núcleo lógico. RSS es una estimación muestreada; su suma '
        'puede contar páginas compartidas más de una vez. No disponible no significa cero.</p>'
        '<div class="scroll"><table><thead><tr><th>Fase</th><th>Muestras</th><th>CPU auxiliar media %</th>'
        '<th>RSS auxiliar máximo MiB</th><th>RSS monitor máximo MiB</th><th>Máximo de sensores °C</th>'
        '</tr></thead><tbody>'+''.join(rows)+'</tbody></table></div><h2>Disponibilidad de temperatura</h2><pre>'+
        esc(json.dumps(report['temperature'],ensure_ascii=False,indent=2))+'</pre><h2>Trabajo realizado</h2><pre>'+
        esc(json.dumps(report['worker_result'],ensure_ascii=False,indent=2))+
        '</pre><p><a href="report.json">Evidencia JSON y muestras</a></p></html>')


def write_report(report,parent):
    parent=Path(parent);parent.mkdir(parents=True,exist_ok=True)
    folder=Path(tempfile.mkdtemp(prefix='resources-master04-',dir=parent)).resolve()
    write_private(folder/'report.json',json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    write_private(folder/'report.html',render_report(report))
    return folder
