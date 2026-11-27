"""Auditar candidata sin instalar, publicar ni cambiar el núcleo."""
import argparse,html,json,tempfile
from pathlib import Path
from immune_local.release_audit import audit
from immune_local.local_setup import safe_directory
from immune_local.clamav_validation import write_private

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,default=Path(__file__).resolve().parent)
    p.add_argument('--reports',type=Path,default=Path('reports'));a=p.parse_args()
    try:
        result=audit(a.root);parent=safe_directory(a.reports);parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        folder=Path(tempfile.mkdtemp(prefix='release-master30-',dir=parent.resolve()))
        write_private(folder/'report.json',json.dumps(result,ensure_ascii=False,indent=2))
        write_private(folder/'report.html','<!doctype html><meta charset="utf-8"><title>IMMUNE · Paso 30</title><h1>Candidata de laboratorio</h1><pre style="white-space:pre-wrap">'+html.escape(json.dumps(result,ensure_ascii=False,indent=2))+'</pre>')
        print(json.dumps(result,ensure_ascii=False,indent=2));print('Informe visual:',folder/'report.html')
        # Integridad aprobada no significa lanzamiento comercial autorizado o validado.
        return 0 if result['status']=='laboratory_candidate_verified_commercial_blocked' else 1
    except (OSError,ValueError) as error:print('ERROR:',str(error));return 1
if __name__=='__main__':raise SystemExit(main())
