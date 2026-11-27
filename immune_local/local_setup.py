"""Preparación local y verificación explícita; no instalar paquetes ni servicios."""
import html
import json
import os
from pathlib import Path
import platform
import stat
import sys
import tempfile
import venv
from .runtime import bounded_run
from .clamav_validation import write_private

ROOT=Path(__file__).resolve().parents[1]
TOOLS={'bubblewrap':'/usr/bin/bwrap','strace':'/usr/bin/strace',
       'clamav':'/usr/bin/clamscan','freshclam':'/usr/bin/freshclam'}
LIMITATION=('Verificación del entorno local con tres pruebas benignas fijas y EICAR/control. '
            'No certifica protección antivirus, zero-days, aislamiento frente al kernel ni resistencia a root. '
            'No instala ni inicia un servicio IMMUNE y no descarga modelos.')


def dependency_report():
    return {name:{'path':path,'available':Path(path).is_file() and os.access(path,os.X_OK)}
            for name,path in TOOLS.items()}


def require_user():
    if os.geteuid()==0:raise ValueError('Ejecuta preparar/verificar SIN sudo; las operaciones de sistema son otro comando.')
    if platform.system()!='Linux' or sys.version_info<(3,10):raise ValueError('Se requiere Linux y Python 3.10+.')


def safe_directory(path):
    path=Path(path).absolute()
    # No atravesar enlaces en destinos; no modificar carpetas ajenas ni cambiar sus permisos.
    for parent in (path,*path.parents):
        if parent.is_symlink():raise ValueError('Destino con enlace simbólico: '+str(parent))
    if path.exists():
        item=path.lstat()
        if not stat.S_ISDIR(item.st_mode) or item.st_uid!=os.getuid() or item.st_mode & 0o022:
            raise ValueError('Destino debe ser un directorio de este usuario sin escritura de terceros.')
    return path


def command(argv,timeout=15,memory_mb=768):
    try:
        code,text=bounded_run([str(x) for x in argv],timeout=timeout,memory_mb=memory_mb,output_limit=131072)
        try:data=json.loads(text)
        except ValueError:data=None
        return {'exit_code':code,'data':data,'diagnostic':text[-1500:] if data is None else ''}
    except (OSError,ValueError,TimeoutError) as exc:
        return {'exit_code':None,'data':None,'diagnostic':str(exc)}


def validate_venv(path,runner=command):
    path=safe_directory(path);python=path/'bin/python'
    if not (path/'pyvenv.cfg').is_file() or not python.is_file():raise ValueError('Entorno virtual incompleto: '+str(path))
    result=runner([python,'-I','-c','import sys,json; print(json.dumps({"prefix":sys.prefix,"base":sys.base_prefix,"version":list(sys.version_info[:3])}))'])
    data=result['data']
    if result['exit_code']!=0 or not isinstance(data,dict) or data.get('prefix')!=str(path) or data.get('prefix')==data.get('base'):
        raise ValueError('El intérprete no pertenece a ese entorno virtual.')
    if tuple(data.get('version',[]))<(3,10):raise ValueError('Versión Python insuficiente en el entorno.')
    return python


def prepare_environment(path,runner=command):
    path=safe_directory(path)
    if path.exists() and not (path/'pyvenv.cfg').is_file():
        raise ValueError('Destino existente sin pyvenv.cfg; no se sobrescribe ni limpia.')
    created=not path.exists()
    if created:
        # Núcleo estándar: no descargar pip ni paquetes. Repetir no reinstala el entorno.
        # El instalador es secuencial: crear con permisos privados y restaurar la máscara.
        previous_mask=os.umask(0o077)
        try:
            venv.EnvBuilder(with_pip=False).create(path)
        finally:
            os.umask(previous_mask)
    python=validate_venv(path,runner)
    return python,created


def accepted_observation(case,result):
    expected='control_observed' if case=='control' else 'policy_denial_observed'
    return (result['exit_code']==0 and isinstance(result['data'],dict) and
            result['data'].get('status')==expected and result['data'].get('original_intact') is True and
            result['data'].get('scope')=='fixed_benign_fixture_only' and
            result['data'].get('original_user_sample_executed') is False)


def run_setup(action='check',venv_path=None,state_path=None,runner=command):
    if action not in ('check','prepare','verify'):raise ValueError('Acción desconocida')
    venv_path=Path(venv_path or ROOT/'venv').absolute();state_path=Path(state_path or ROOT/'estado_instalacion').absolute()
    report={'stage':'master_step_05_local_setup','action':action,'status':'checked',
            'dependencies':dependency_report(),'checks':[],'errors':[],
            'environment':{'python':platform.python_version(),'system':platform.system()},
            'venv':str(venv_path.absolute()),'state':str(state_path.absolute()),
            'venv_created':False,'runtime_verified':False,'system_modified':False,
            'service_installed':False,'slm_run':False,'active_rules_changed':False,'limitation':LIMITATION}
    report['runtime_dependencies_complete']=all(v['available'] for v in report['dependencies'].values())
    if action=='check':return report  # Solo existencia; no afirmar que los motores funcionan.
    try:
        require_user()
        python,created=prepare_environment(venv_path,runner) if action=='prepare' else (validate_venv(venv_path,runner),False)
        report['venv_created']=created
        safe_directory(state_path)
        init=runner([python,ROOT/'immune.py','--state',state_path,'init'])
        init_ok=(init['exit_code']==0 and isinstance(init['data'],dict) and
                 init['data'].get('self_defense',{}).get('no_new_privs') is True and
                 init['data'].get('self_defense',{}).get('dumpable') is False)
        report['checks'].append({'name':'core_init','passed':init_ok,'result':init})
        if not init_ok:raise ValueError('No se inicializó el núcleo con sus barreras existentes.')
        if action=='prepare':report['status']='prepared';return report
        status=runner([python,ROOT/'immune.py','--state',state_path,'status'],timeout=12)
        data=status['data'] if isinstance(status['data'],dict) else {}
        probe_ok=status['exit_code']==0 and data.get('sandbox',{}).get('available') is True
        report['checks'].append({'name':'sandbox_probe','passed':probe_ok,'result':status})
        # Cada verificación conserva evidencia en una carpeta distinta del estado operativo.
        trials=state_path/'setup_trials';trials.mkdir(mode=0o700,exist_ok=True)
        safe_directory(trials)
        with tempfile.TemporaryDirectory(prefix='benign-',dir=trials) as temp:
            for case in ('control','write_denied','network_denied'):
                if probe_ok and report['dependencies']['strace']['available']:
                    result=runner([python,ROOT/'immune_layers.py','--state',Path(temp)/case,
                                   'observe-lab',case,'--execute-benign'],timeout=15)
                    passed=accepted_observation(case,result)
                else:result={'reason':'No se ejecuta: sandbox o strace no disponible.'};passed=False
                report['checks'].append({'name':case,'passed':passed,'result':result})
        if report['dependencies']['clamav']['available']:
            clam=runner([python,ROOT/'lab_clamav_validation.py','--run','--reports',state_path/'clamav_reports'],
                        timeout=180,memory_mb=2048)
            # Este CLI imprime resumen humano, no JSON; su código 0 solo corresponde al contrato passed.
            passed=clam['exit_code']==0
        else:clam={'reason':'ClamAV no instalado; EICAR no analizado.'};passed=False
        report['checks'].append({'name':'clamav_eicar_and_control','passed':passed,'result':clam})
        report['runtime_verified']=all(c['passed'] for c in report['checks']) and report['runtime_dependencies_complete']
        report['status']='verified' if report['runtime_verified'] else 'blocked'
    except (OSError,ValueError,RuntimeError) as exc:
        report['status']='blocked';report['errors'].append(str(exc))
    return report


def write_setup_report(report,parent):
    parent=Path(parent);parent.mkdir(parents=True,exist_ok=True)
    folder=Path(tempfile.mkdtemp(prefix='setup-master05-',dir=parent)).resolve()
    esc=lambda v:html.escape(str(v),quote=True)
    rows=[]
    for check in report['checks']:
        rows.append('<tr><td>'+esc(check['name'])+'</td><td>'+('Aprobado' if check['passed'] else 'No aprobado')+'</td></tr>')
    document=('<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>IMMUNE · Paso 5</title><style>body{font:16px system-ui;max-width:1100px;margin:30px auto;padding:20px;'
        'background:#101925;color:#e8edf3}h1,a{color:#7bddd1}td,th{border:1px solid #405066;padding:12px}'
        'pre{white-space:pre-wrap;overflow-wrap:anywhere}</style><h1>IMMUNE · Plan maestro · Paso 5</h1><p>Estado: '+
        esc(report['status'])+'</p><p>'+esc(LIMITATION)+'</p><table><tr><th>Comprobación</th><th>Resultado</th></tr>'+''.join(rows)+
        '</table><h2>Dependencias</h2><pre>'+esc(json.dumps(report['dependencies'],ensure_ascii=False,indent=2))+
        '</pre><h2>Errores</h2><pre>'+esc(json.dumps(report['errors'],ensure_ascii=False,indent=2))+
        '</pre><p>prepared solo prepara el núcleo; verified requiere todas las comprobaciones de esta ejecución.</p>'
        '<p><a href="report.json">Evidencia completa</a></p></html>')
    write_private(folder/'report.json',json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    write_private(folder/'report.html',document)
    return folder
