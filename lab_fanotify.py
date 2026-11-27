"""Plan por defecto; prueba real solo de archivo generado con permiso explícito."""
import argparse,json,os,sys,tempfile
from pathlib import Path
# -I en sudo excluye rutas ambientales; usar solo el directorio de esta entrega.
sys.path.insert(0,str(Path(__file__).resolve().parent))
from immune_local.fanotify_lab import run_lab

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--operator',required=True);parser.add_argument('--execute-benign',action='store_true');args=parser.parse_args()
    if not args.execute_benign:
        print(json.dumps({'stage':'master_step_33_plan','status':'plan_only','operator':args.operator,'requires_sudo_for_permission_group':True,'scope':'new_temporary_benign_file','system_wide_enforcement':False},indent=2));return 0
    result=run_lab(args.operator)
    # Informe de root queda privado. No escribir en carpetas controladas por otro UID.
    folder=Path(tempfile.mkdtemp(prefix='immune-fan33-report-',dir='/var/tmp'))
    path=folder/'report.json';path.write_text(json.dumps(result,ensure_ascii=False,indent=2));path.chmod(0o600)
    print(json.dumps(result,ensure_ascii=False,indent=2));print('Informe privado:',path)
    return 0 if result['status']=='passed_fixed_open_permissions' else 1
if __name__=='__main__':
    try:raise SystemExit(main())
    except (OSError,ValueError,KeyError) as exc:print('ERROR:',str(exc),file=sys.stderr);raise SystemExit(1)
