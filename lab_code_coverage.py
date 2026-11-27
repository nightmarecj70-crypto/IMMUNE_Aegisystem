"""Paso 4: medir errores y cobertura del AST; no cambia las reglas."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
from immune_local.coverage_eval import evaluate,render_html

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cases',type=Path,default=Path(__file__).parent/'examples/coverage_cases_v1.json')
    args=parser.parse_args()
    try:
        with args.cases.open('rb') as handle:data=handle.read(1024*1024+1)
        if len(data)>1024*1024:raise ValueError('El conjunto supera 1 MiB')
        report=evaluate(json.loads(data));report['dataset_sha256']=hashlib.sha256(data).hexdigest()
        # Carpeta persistente del proyecto, única por corrida.
        root=Path(__file__).parent/'reports';root.mkdir(exist_ok=True)
        folder=Path(tempfile.mkdtemp(prefix='coverage-',dir=root))
        (folder/'report.json').write_text(json.dumps(report,ensure_ascii=True,indent=2),encoding='utf-8')
        (folder/'report.html').write_text(render_html(report),encoding='utf-8')
        print(json.dumps({k:v for k,v in report.items() if k!='details'},ensure_ascii=True,indent=2))
        print('Informe visual: '+str(folder/'report.html'))
        print('Evidencia: '+str(folder/'report.json'))
        print('Evaluación completada. Completar el informe NO significa aprobar protección.')
        return 0
    except (OSError,ValueError,TypeError,RecursionError) as exc:
        print('No se completó la evaluación: '+str(exc));return 1

if __name__=='__main__':raise SystemExit(main())
