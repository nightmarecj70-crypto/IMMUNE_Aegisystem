"""Demostración con un ejecutor fijo benigno; ninguna entrada arbitraria se ejecuta."""
import json, sys, subprocess, tempfile
from pathlib import Path
from immune_local.active_flow import ActiveFlow, digest

FIXTURE = b"print('IMMUNE_FIXED_BENIGN_CONTROL')\n"

def fixed_runner(data):
    # Lista exacta de bytes: no lanzar archivos aportados ni comandos del usuario.
    if data != FIXTURE:raise ValueError('Solo control fijo autorizado.')
    subprocess.run([sys.executable,'-I','-c',FIXTURE.decode('ascii')],check=True,timeout=3,capture_output=True)

def main():
    parent=Path('reports');parent.mkdir(mode=0o700,exist_ok=True)
    folder=Path(tempfile.mkdtemp(prefix='flow-master31-',dir=parent))
    flow=ActiveFlow(folder/'state');calls=[]
    def runner(data):
        fixed_runner(data);calls.append(digest(data))
    try:
        item=flow.submit(FIXTURE,lambda data:'no_match')
        blocked=flow.dispatch(item,runner)
        assert not calls and blocked['runner_called'] is False
        flow.approve(item,digest(FIXTURE),acknowledge_risk=True)
        allowed=flow.dispatch(item,runner)
        replay=flow.dispatch(item,runner)
        recovered=flow.restore_bytes(item)
        assert len(calls)==1 and recovered==FIXTURE and not replay['runner_called']
        report={'stage':'master_step_31_fixed_managed_flow','status':'passed_fixed_fixture',
          'blocked_before_approval':True,'fixed_benign_runner_calls':len(calls),'duplicate_dispatch_blocked':True,
          'recovered_bytes_exact':True,'original_files_modified':False,'arbitrary_samples_executed':False,
          'fixed_benign_control_executed':True,'system_wide_enforcement':False,'os_sandbox_used':False,
          'commercial_release_ready':False,'trust_auto_added':False,
          'limitation':'Puerta cooperativa en flujo propio. No intercepta otros procesos; el mismo UID puede modificar estado y código. La aprobación del operador no demuestra seguridad.'}
        (folder/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
        print(json.dumps(report,ensure_ascii=False,indent=2));print('Informe:',folder/'report.json')
    finally:flow.close()
if __name__=='__main__':main()
