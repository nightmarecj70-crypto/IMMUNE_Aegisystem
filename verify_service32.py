"""Comprobar el servicio propio instalado sin modificar configuración."""
import json,os,pwd,subprocess
from pathlib import Path
from immune_local.service_broker import call

EXPECTED={'User':'immune32','Group':'immune32','NoNewPrivileges':'yes','ProtectSystem':'strict','ProtectHome':'yes',
 'PrivateNetwork':'yes','PrivateTmp':'yes','PrivateDevices':'yes','KillMode':'control-group',
 'ProtectKernelTunables':'yes','ProtectKernelLogs':'yes'}

def main():
    if os.getuid()==0:raise ValueError('Verificar desde tu usuario normal, sin sudo.')
    uid=pwd.getpwnam('immune32').pw_uid
    query=['systemctl','show','immune-lab32.service','--no-pager']
    for key in [*EXPECTED,'MainPID','ActiveState']:query+=['--property='+key]
    output=subprocess.run(query,check=True,capture_output=True,text=True,timeout=5).stdout
    props=dict(line.split('=',1) for line in output.splitlines() if '=' in line)
    status=call('/run/immune-lab32/broker.sock',{'command':'status'},uid)
    if not status.get('ok'):raise ValueError('Servicio rechazó esta identidad.')
    data=status['result'];guard=data['guard']
    code=Path('/opt/immune-lab32-r1/service_entry.py').stat();state=Path('/var/lib/immune-lab32').stat()
    executor_uid=pwd.getpwnam('immune32exec').pw_uid
    executor_code=Path('/opt/immune-lab32-r1/executor_entry.py').stat()
    executor_query=['systemctl','show','immune-exec32.service','--no-pager','--property=User','--property=ActiveState','--property=NoNewPrivileges','--property=ProtectSystem','--property=ProtectHome','--property=PrivateNetwork','--property=ProtectKernelTunables','--property=ProtectKernelLogs','--property=InaccessiblePaths']
    executor_output=subprocess.run(executor_query,check=True,capture_output=True,text=True,timeout=5).stdout
    executor_props=dict(line.split('=',1) for line in executor_output.splitlines() if '=' in line)
    executor_expected={'User':'immune32exec','ActiveState':'active','NoNewPrivileges':'yes','ProtectSystem':'strict','ProtectHome':'yes','PrivateNetwork':'yes','ProtectKernelTunables':'no','ProtectKernelLogs':'no'}
    checks={'properties_match':all(props.get(k)==v for k,v in EXPECTED.items()),'active':props.get('ActiveState')=='active',
      'dedicated_uid':data['service_uid']==uid and uid!=os.getuid() and uid!=0,
      'guard_verified':guard.get('no_new_privs') is True and guard.get('dumpable')==0 and guard.get('core_limits')==[0,0],
      'root_owned_code':code.st_uid==0 and code.st_mode&0o022==0,'operator_cannot_write_code':not os.access('/opt/immune-lab32-r1/service_entry.py',os.W_OK),
      'private_state':state.st_uid==uid and state.st_mode&0o777==0o700,'operator_cannot_access_state':not os.access('/var/lib/immune-lab32',os.R_OK|os.X_OK),
      'sandbox_probe_available':data['sandbox_probe'].get('available') is True,
      'executor_guard_verified':data['sandbox_probe'].get('guard',{}).get('no_new_privs') is True and data['sandbox_probe'].get('guard',{}).get('dumpable')==0,
      'executor_code_protected':executor_code.st_uid==0 and executor_code.st_mode&0o022==0 and not os.access('/opt/immune-lab32-r1/executor_entry.py',os.W_OK),
      'executor_different_uid':data['sandbox_probe'].get('executor_uid')==executor_uid and executor_uid not in (0,uid,os.getuid()),
      'executor_properties_match':all(executor_props.get(k)==v for k,v in executor_expected.items()),
      'executor_state_hidden':all(path in executor_props.get('InaccessiblePaths','') for path in ('/var/lib/immune-lab32','/etc/immune-lab32'))}
    result={'stage':'master_step_32_installed_service_check','status':'settings_observed' if all(checks.values()) else 'blocked',
      'checks':checks,'properties':props,'executor_properties':executor_props,'broker':data,'root_resistant':False,'commercial_release_ready':False,
      'limitation':'Propiedades de servicio y permisos observados; no auditoría exhaustiva ni prueba de todos los mecanismos. Ejecutar controles fijos para validar sandbox bajo esta unidad.'}
    print(json.dumps(result,ensure_ascii=False,indent=2));return 0 if all(checks.values()) else 1
if __name__=='__main__':
    try:raise SystemExit(main())
    except (OSError,ValueError,KeyError,subprocess.CalledProcessError) as exc:print('ERROR:',str(exc));raise SystemExit(1)
