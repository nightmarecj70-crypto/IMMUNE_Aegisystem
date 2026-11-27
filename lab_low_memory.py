"""Paso 24: presupuestos de proceso y comprobación opcional de tamaño VM."""
import argparse
import html
import json
from pathlib import Path
import tempfile
from immune_local.low_memory import evaluate,worker
from immune_local.local_setup import safe_directory


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',nargs='?',default='run',choices=('run','_worker'))
    parser.add_argument('--job',type=Path)
    parser.add_argument('--expected-vm-mib',type=int,choices=(2048,4096))
    args=parser.parse_args()
    if args.action=='_worker':
        if args.job is None:parser.error('Falta --job.')
        return worker(safe_directory(args.job))
    root=Path(__file__).resolve().parent/'reports';root.mkdir(exist_ok=True)
    folder=Path(tempfile.mkdtemp(prefix='low-memory-master24-',dir=root))
    print('Dos auxiliares consecutivos con carga ficticia. Espera el informe.',flush=True)
    try:report=evaluate(folder,Path(__file__).resolve(),args.expected_vm_mib)
    except (OSError,ValueError) as error:
        report={'stage':'master_step_24_low_memory','status':'failed','error':str(error)}
    text=json.dumps(report,ensure_ascii=False,indent=2)
    (folder/'report.json').write_text(text,encoding='utf-8')
    (folder/'report.html').write_text('<meta charset="utf-8"><h1>IMMUNE · Paso 24 · Memoria</h1>'
        '<p>Límite virtual del auxiliar y RAM de la VM son distintos.</p><pre>'+html.escape(text)+'</pre>',encoding='utf-8')
    print(text);print('Informe visual:',folder/'report.html')
    return 0 if report['status'] in ('process_profiles_completed','vm_size_observed_and_workload_completed') else 1

if __name__=='__main__':raise SystemExit(main())
