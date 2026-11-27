"""36A: comprobar motores y broker antes de diseñar carga prolongada."""
import argparse,html,json,os,tempfile
from pathlib import Path
from immune_local.stack_short import broker_status,summarize
from immune_local.integrated_lab import supervise,validate_duration
from immune_local.clamav_validation import write_private

def main():
 p=argparse.ArgumentParser();p.add_argument('--run',action='store_true');p.add_argument('--config',type=Path);p.add_argument('--duration',type=int,default=60);a=p.parse_args()
 validate_duration(a.duration)
 if not a.run:print('Plan36A: motores locales y consulta broker; --run --config requiere fixtures benignos. No se ejecutó nada.');return 0
 if os.getuid()==0:raise ValueError('Ejecutar como operador, sin sudo.')
 if not a.config or not a.config.is_file():raise ValueError('Falta configuración real SLM. No marcar motores ausentes como aprobados.')
 before=broker_status()
 if not before['sandbox_available']:raise ValueError('Sandbox del servicio no disponible; no iniciar carga.')
 root=Path(__file__).resolve().parent;parent=root/'reports';parent.mkdir(mode=0o700,exist_ok=True)
 folder=Path(tempfile.mkdtemp(prefix='stack-master36-',dir=parent));print('Trabajo:',folder,flush=True)
 report=supervise(folder,root/'lab_integrated.py',a.duration,a.config.resolve(),True)
 try:after=broker_status()
 except Exception as exc:after={'responsive':False,'reason':str(exc)[:300]}
 result=summarize(report,before,after)
 write_private(folder/'stack36.json',json.dumps(result,ensure_ascii=False,indent=2))
 write_private(folder/'stack36.html','<!doctype html><meta charset="utf-8"><h1>IMMUNE36A</h1><pre>'+html.escape(json.dumps(result,ensure_ascii=False,indent=2))+'</pre>')
 print(json.dumps({'status':result['status'],'components':{k:v.get('status') for k,v in report.get('components',{}).items()},'broker_before':before,'broker_after':after,'forty_eight_hours_completed':False},indent=2))
 print('Evidencia:',folder/'stack36.json');return 0 if result['status']=='short_scope_completed' else 1
if __name__=='__main__':
 try:raise SystemExit(main())
 except (OSError,ValueError,KeyError) as exc:raise SystemExit('ERROR: '+str(exc))
