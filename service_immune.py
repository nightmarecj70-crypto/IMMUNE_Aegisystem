"""CLI local del servicio dedicado y controles benignos incorporados."""
import argparse,json,pwd,sys,tempfile
from immune_local.clamav_validation import write_private
from immune_local.av_retention import checked_directory
from pathlib import Path
from immune_local.service_broker import serve,call,FIXTURES

def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='action',required=True)
    server=sub.add_parser('serve');server.add_argument('--config',type=Path,required=True)
    for name in ('status','demo'):
        part=sub.add_parser(name);part.add_argument('--socket',type=Path,default=Path('/run/immune-lab32/broker.sock'))
        if name=='demo':part.add_argument('--execute-benign',action='store_true')
    args=parser.parse_args()
    if args.action=='serve':
        data=json.loads(args.config.read_text())
        if set(data)!={'operator_uid'}:raise ValueError('Configuración incompatible.')
        serve('/var/lib/immune-lab32','/run/immune-lab32',data['operator_uid']);return 0
    service_uid=pwd.getpwnam('immune32').pw_uid
    def request(data):
        response=call(args.socket,data,service_uid)
        if not response.get('ok'):raise RuntimeError(json.dumps(response,ensure_ascii=False))
        return response['result']
    status=request({'command':'status'})
    if args.action=='status':print(json.dumps(status,ensure_ascii=False,indent=2));return 0
    if not args.execute_benign:raise ValueError('Añade --execute-benign para los cuatro controles fijos.')
    cases=[]
    for name in FIXTURES:
        item=request({'command':'submit','case':name});ident=item['id']
        before=request({'command':'dispatch','id':ident})
        if before['runner_called']:raise RuntimeError('Contención previa falló.')
        request({'command':'approve','id':ident,'sha256':item['sha'],'acknowledge_risk':True})
        executed=request({'command':'dispatch','id':ident})
        replay=request({'command':'dispatch','id':ident});recovery=request({'command':'recover_check','id':ident})
        passed=(executed.get('observation',{}).get('fixture_check_passed') is True and replay['runner_called'] is False and recovery['sha256']==item['sha'])
        cases.append({'case':name,'passed':passed,'blocked_before_approval':True,'execution':executed,'replay_blocked':not replay['runner_called'],'recovery':recovery})
    result={'stage':'master_step_32_dedicated_service_demo','status':'passed_fixed_controls' if all(c['passed'] for c in cases) else 'failed',
      'service':status,'cases':cases,'system_wide_enforcement':False,'commercial_release_ready':False,
      'limitation':'Servicio de laboratorio con cuatro controles fijos. Sin vigilancia global, autenticación por proceso dentro del mismo UID ni resistencia a root. Ejecutor y broker usan cuentas distintas; el ejecutor no accede al estado del broker.'}
    parent=Path('reports');parent.mkdir(mode=0o700,exist_ok=True);checked_directory(parent)
    folder=Path(tempfile.mkdtemp(prefix='service-master32-',dir=parent))
    write_private(folder/'report.json',json.dumps(result,ensure_ascii=False,indent=2))
    print(json.dumps(result,ensure_ascii=False,indent=2));print('Informe:',folder/'report.json');return 0 if result['status']=='passed_fixed_controls' else 1
if __name__=='__main__':
    try:raise SystemExit(main())
    except (OSError,ValueError,RuntimeError,KeyError) as exc:print('ERROR:',str(exc),file=sys.stderr);raise SystemExit(1)
