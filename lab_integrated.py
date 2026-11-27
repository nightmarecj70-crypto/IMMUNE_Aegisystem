"""Paso 29: carga benigna integrada, sin nube ni muestras ajenas."""
import argparse,json,os,resource,tempfile
from pathlib import Path
from immune_local import integrated_lab as lab
from immune_local.local_setup import safe_directory
from immune_local.clamav_validation import write_private

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',nargs='?',choices=('run','_worker'),default='run')
    p.add_argument('--run',action='store_true',help='Autoriza las pruebas fijas benignas con motores locales.')
    p.add_argument('--light',action='store_true',help='Solo carga estática; no ejecutar copias ni motores.')
    p.add_argument('--duration',type=int,default=60);p.add_argument('--config',type=Path)
    p.add_argument('--reports',type=Path,default=Path('reports'));p.add_argument('--job',type=Path)
    p.add_argument('--component',choices=('static','clamav','sandbox','slm'))
    a=p.parse_args()
    try:
        lab.validate_duration(a.duration);os.umask(0o077)
        if a.action=='_worker':
            if not a.job or not a.component:raise ValueError('Auxiliar sin carpeta/componente.')
            folder=safe_directory(a.job)
            resource.setrlimit(resource.RLIMIT_AS,((512 if a.component=='static' else 6144)*1024*1024,)*2)
            resource.setrlimit(resource.RLIMIT_FSIZE,(8*1024*1024,)*2)
            resource.setrlimit(resource.RLIMIT_CPU,(360,360));os.nice(10)
            try:result=lab.component(a.component,folder,a.duration,a.config)
            except Exception as error:result={'status':'error','reason':str(error)[:1000]}
            write_private(folder/'result.json',json.dumps(result,ensure_ascii=False));return 0 if result['status']=='passed' else 2
        if a.run and a.light:raise ValueError('Elige --run o --light, no ambos.')
        if not a.run and not a.light:
            print('Plan: AST/HTML/caché simultáneos con ClamAV, sandbox y SLM secuenciales. Usa --light o --run; no se ejecutó nada.');return 0
        parent=safe_directory(a.reports);parent.mkdir(parents=True,mode=0o700,exist_ok=True)
        folder=Path(tempfile.mkdtemp(prefix='integrated-master29-',dir=parent.resolve()))
        print('Trabajo:',folder,flush=True);print('Espera el informe; motores ausentes no cuentan como aprobados.',flush=True)
        report=lab.supervise(folder,Path(__file__).resolve(),a.duration,a.config,not a.light)
        print(json.dumps({k:report[k] for k in ('stage','status','elapsed_seconds','code_unchanged','monitor_samples','sampled_process_tree_peak_rss_mib','overlap_observed','full_stack_validated')},ensure_ascii=False,indent=2))
        print('Componentes:',json.dumps({k:v['status'] for k,v in report['components'].items()}));print('Informe visual:',folder/'report.html');print('Evidencia:',folder/'report.json')
        return 0 if report['status']=='completed_requested_fixtures' else 2 if report['status']=='partial' else 1
    except (OSError,ValueError) as error:print('ERROR:',str(error));return 1
if __name__=='__main__':raise SystemExit(main())
