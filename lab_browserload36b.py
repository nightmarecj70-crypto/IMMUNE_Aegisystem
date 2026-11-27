"""Prueba corta navegador/servicio propios, sin SLM/ClamAV simultáneos."""
import argparse,html,json,os,tempfile,threading,zipfile
from pathlib import Path
from http.server import HTTPServer
from immune_local.browser_load import browser_round,service_round,counts_pass,request_accounting,identified_page,final_status
from immune_local.integrated_lab import hashes
import lab_browser34 as fixture
from urllib.parse import urlsplit,parse_qs

REQUESTS=[]
class ObservedHandler(fixture.Handler):
    def handle_request(self):
        parsed=urlsplit(self.path)
        if parsed.path=='/' and self.command=='GET':
            rounds=parse_qs(parsed.query).get('round',[])
            if len(rounds)!=1 or rounds[0] not in ('r0','r1','r2'):return self.respond(400,b'Ronda requerida')
            return self.respond(200,identified_page(fixture.PAGE,rounds[0]))
        if parsed.path in ("/control","/redirect","/blocked","/submit","/download"):
            values=parse_qs(parsed.query).get("attempt",[])
            if len(REQUESTS)>=32:raise ValueError("Presupuesto de solicitudes excedido.")
            REQUESTS.append({"path":parsed.path,"method":self.command,"attempt":values[0] if len(values)==1 else None})
        return super().handle_request()
    do_GET=handle_request
    do_POST=handle_request

def main():
    p=argparse.ArgumentParser();p.add_argument('--run',action='store_true');p.add_argument('--browser-only',action='store_true');p.add_argument('--geckodriver',default='/snap/bin/geckodriver');p.add_argument('--rounds',type=int,default=2);a=p.parse_args()
    if not 1<=a.rounds<=3:raise ValueError('Rondas entre1 y3.')
    if not a.run:print('Plan36B: Firefox de prueba, servidor loopback y controles servicio. Nada ejecutado.');return 0
    if os.getuid()==0:raise ValueError('Sin sudo, como operador.')
    executable=Path(a.geckodriver)
    if not executable.is_file() or not os.access(executable,os.X_OK):raise ValueError('Falta geckodriver explícito: '+str(executable))
    # Ruta explícita evita descargas automáticas de Selenium Manager.
    from selenium import webdriver
    import selenium
    from selenium.webdriver.firefox.service import Service
    root=Path(__file__).resolve().parent;parent=root/'reports';parent.mkdir(mode=0o700,exist_ok=True)
    folder=Path(tempfile.mkdtemp(prefix='browserload36b-',dir=parent));print('Trabajo:',folder,flush=True)
    result={'stage':'master_step_36b_browser_service','status':'incomplete','rounds':[],'selenium_version':selenium.__version__,'driver':str(executable),'full_stack_48h':False,'commercial_release_ready':False,'worker_crash_recovery_tested':False}
    before=hashes();server=None;driver=None
    profiles=Path.home()/'immune-lab36b-profiles';profiles.mkdir(mode=0o700,exist_ok=True)
    # Mantener perfiles de automatización fuera del perfil personal y accesibles a Snap.
    if profiles.is_symlink() or profiles.stat().st_uid!=os.getuid() or profiles.stat().st_mode&0o077:raise ValueError('Directorio perfiles inseguro.')
    try:
        fixture.COUNTS.update({k:0 for k in fixture.COUNTS});REQUESTS.clear()
        server=HTTPServer(('127.0.0.1',8765),ObservedHandler);threading.Thread(target=server.serve_forever,daemon=True).start()
        addon=folder/'extension34.xpi'
        with zipfile.ZipFile(addon,'w') as z:
            for file in (root/'extension34').iterdir():
                if file.is_file():z.write(file,file.name)
        for index in range(a.rounds):
            options=webdriver.FirefoxOptions()
            binary=Path('/snap/firefox/current/usr/lib/firefox/firefox')
            if not binary.is_file():raise ValueError('Firefox Snap no encontrado en ruta esperada; compartir diagnóstico, sin descarga automática.')
            options.binary_location=str(binary)
            options.set_preference('browser.shell.checkDefaultBrowser',False)
            options.set_preference('datareporting.healthreport.uploadEnabled',False)
            options.set_preference('toolkit.telemetry.enabled',False)
            options.set_preference('network.prefetch-next',False)
            options.set_preference('network.dns.disablePrefetch',True)
            service=Service(executable_path=str(executable),service_args=['--profile-root',str(profiles)],log_output=str(folder/f'gecko-{index}.log'))
            driver=webdriver.Firefox(service=service,options=options);driver.set_page_load_timeout(15)
            driver.install_addon(str(addon),temporary=True)
            # Cada ronda crea una sesión nueva: reinicio ordenado, no caída de worker.
            browser=browser_round(driver,index);broker={'status':'not_repeated'} if a.browser_only else service_round()
            result['rounds'].append({'browser':browser,'service':broker})
            driver.quit();driver=None
        result['server_counts']=dict(fixture.COUNTS)
        result['received_requests']=list(REQUESTS)
        result['request_accounting']=request_accounting(fixture.COUNTS,a.rounds,REQUESTS)
        result['source_unchanged']=hashes()==before
        passed=counts_pass(fixture.COUNTS,a.rounds,REQUESTS) and (a.browser_only or all(r['service']['passed'] for r in result['rounds'])) and result['source_unchanged']
        result['status']=('passed_short_browser_only' if a.browser_only else 'passed_short_browser_service') if passed else 'failed'
        result['service_retested']=not a.browser_only
    except Exception as exc:
        result.update(status='blocked_or_failed',reason=type(exc).__name__+': '+str(exc)[:1500])
        if driver is not None:
            try:result['failure_page']={'url':driver.current_url,'body_excerpt':driver.find_element('tag name','body').text[:700]}
            except Exception as diagnostic:result['failure_page']={'diagnostic_error':str(diagnostic)[:300]}
    finally:
        if driver is not None:
            try:driver.quit()
            except Exception as exc:result.update(status='cleanup_failed',cleanup_error=str(exc)[:300])
        if server is not None:
            server.shutdown();server.server_close()
            result['server_counts']=dict(fixture.COUNTS)
            result['received_requests']=list(REQUESTS)
            result['request_accounting']=request_accounting(fixture.COUNTS,a.rounds,REQUESTS)
        result['source_unchanged']=hashes()==before
        result['status']=final_status(result['status'],result.get('request_accounting',{}),result['source_unchanged'])
        result['limitation']='Dos/tres sesiones de Firefox local y controles fijos del servicio; sin48h, SLM/ClamAV simultáneos, memoria/temperatura global, caída de worker ni auditoría externa. Rechazo de solicitud y reinicio ordenado no prueban recuperación ante sabotaje. No usa perfil personal, malware ni sitios externos.'
        (folder/'report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
        (folder/'report.html').write_text('<!doctype html><meta charset="utf-8"><pre>'+html.escape(json.dumps(result,ensure_ascii=False,indent=2))+'</pre>')
    print(json.dumps(result,ensure_ascii=False,indent=2));print('Evidencia:',folder/'report.json')
    return 0 if result['status'] in ('passed_short_browser_service','passed_short_browser_only') else 1
if __name__=='__main__':
    try:raise SystemExit(main())
    except (OSError,ValueError,ImportError) as exc:raise SystemExit('ERROR: '+str(exc))
