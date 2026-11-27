"""Un ciclo fijo: motores, Firefox local y latido del broker."""
import argparse,json,subprocess,sys
from pathlib import Path
from immune_local.integrated_lab import supervise,stop_owned
from immune_local.stack_short import broker_status

def main():
 p=argparse.ArgumentParser();p.add_argument('--job',type=Path,required=True);p.add_argument('--config',type=Path,required=True);a=p.parse_args()
 root=Path(__file__).resolve().parent;lane=a.job/'engines';lane.mkdir(mode=0o700)
 result={'status':'failed'}
 try:
  before=broker_status();engines=supervise(lane,root/'lab_integrated.py',10,a.config,True)
  log=a.job/'browser.log'
  with log.open('x') as stream:
   child=subprocess.Popen([sys.executable,str(root/'lab_browserload36b.py'),'--run','--browser-only','--geckodriver','/snap/bin/geckodriver','--rounds','1'],stdout=stream,stderr=subprocess.STDOUT)
   try:child.wait(timeout=180)
   finally:
    if child.poll() is None:stop_owned(child)
  after=broker_status();text=log.read_text();line=[s for s in text.splitlines() if s.startswith('Evidencia: ')]
  if not line:raise ValueError('Falta informe navegador.')
  path=Path(line[-1][11:]).resolve();path.relative_to(root/'reports')
  browser=json.loads(path.read_text())
  passed=engines['status']=='completed_requested_fixtures' and engines['code_unchanged'] and child.returncode==0 and browser['status']=='passed_short_browser_only' and all(x['responsive'] and x['sandbox_available'] for x in (before,after))
  result={'status':'passed' if passed else 'failed','engines_status':engines['status'],'browser_status':browser['status'],'broker_before':before,'broker_after':after,'browser_report':str(path)}
 except Exception as exc:result={'status':'failed','reason':type(exc).__name__+': '+str(exc)[:1000]}
 (a.job/'cycle.json').write_text(json.dumps(result,indent=2));return 0 if result['status']=='passed' else 1
if __name__=='__main__':raise SystemExit(main())
