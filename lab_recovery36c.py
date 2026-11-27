"""Plan por defecto; fallos benignos propios solo con --run."""
import argparse,html,json,tempfile
from pathlib import Path
from immune_local.recovery_lab import run_demo

def main():
 p=argparse.ArgumentParser();p.add_argument('--run',action='store_true');a=p.parse_args()
 if not a.run:print('Plan36C: auxiliar propio fijo, salida7 y espera; no detener servicios. --run ejecuta.');return 0
 root=Path(__file__).resolve().parent/'reports';root.mkdir(mode=0o700,exist_ok=True)
 folder=Path(tempfile.mkdtemp(prefix='recovery36c-',dir=root));result=run_demo()
 (folder/'report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));(folder/'report.html').write_text('<!doctype html><meta charset="utf-8"><pre>'+html.escape(json.dumps(result,ensure_ascii=False,indent=2))+'</pre>')
 print(json.dumps(result,ensure_ascii=False,indent=2));print('Evidencia:',folder/'report.json');return 0 if result['status']=='passed_fixed_recovery' else 1
if __name__=='__main__':raise SystemExit(main())
