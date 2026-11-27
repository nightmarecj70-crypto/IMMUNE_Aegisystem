"""Carga benigna local: Firefox temporal y servicio, nunca perfil personal."""
import json,pwd,time
from pathlib import Path
from .service_broker import call,FIXTURES

def counts_pass(counts,rounds,requests=None):
    if requests is not None:return request_accounting(counts,rounds,requests)["passed"]
    return counts.get('control')==rounds and counts.get('redirect')==rounds and all(counts.get(k)==0 for k in ('blocked','submit','download'))

def service_round():
    uid=pwd.getpwnam('immune32').pw_uid;path=Path('/run/immune-lab32/broker.sock')
    def request(value):
        response=call(path,value,uid)
        if not response.get('ok'):raise ValueError('Solicitud de servicio falló: '+str(response.get('error')))
        return response['result']
    # Solicitud inválida propia; no termina ni reconfigura el servicio.
    rejected=call(path,{'command':'invalid_fixed_probe36b'},uid)
    status=request({'command':'status'})
    if rejected.get('ok') is not False or not status.get('sandbox_probe',{}).get('available'):raise ValueError('Rechazo/continuación del servicio no comprobados.')
    cases=[]
    for name in FIXTURES:
        item=request({'command':'submit','case':name});ident=item['id']
        pending=request({'command':'dispatch','id':ident})
        if pending.get('runner_called') is not False:raise ValueError('Acción no aprobada llegó al ejecutor.')
        request({'command':'approve','id':ident,'sha256':item['sha'],'acknowledge_risk':True})
        execution=request({'command':'dispatch','id':ident})
        replay=request({'command':'dispatch','id':ident})
        recovered=request({'command':'recover_check','id':ident})
        ok=execution.get('observation',{}).get('fixture_check_passed') is True and replay.get('runner_called') is False and recovered.get('sha256')==item['sha']
        cases.append({'fixture':name,'passed':ok})
    return {'passed':all(c['passed'] for c in cases),'invalid_request_rejected':True,'service_continued':True,'cases':cases}

def browser_round(driver,round_index=0):
    from selenium.webdriver.common.by import By
    from selenium.common.exceptions import WebDriverException
    base='http://127.0.0.1:8765'
    def home():
        driver.get(base+f'/?round=r{round_index}')
        if 'IMMUNE laboratorio 34' not in driver.find_element(By.TAG_NAME,'body').text:raise ValueError('Página inicial ausente: host/permiso/extensión no disponible.')
    home();control=driver.find_element(By.CSS_SELECTOR,'a[href^="/control?"]')
    if control.get_attribute('href')!=base+f'/control?attempt=r{round_index}_control':raise ValueError('Enlace control no identificado desde el HTML.')
    control.click()
    wait_for_text(driver,'servidor recibio',timeout=10,expected_url=base+f'/control?attempt=r{round_index}_control')
    for selector in ('a[href^="/blocked?"]','form button','a[href^="/download?"]','a[href^="/redirect?"]'):
        home()
        element=driver.find_element(By.CSS_SELECTOR,selector)
        route='/submit' if selector=='form button' else selector.split('\"')[1].rstrip('?')
        token=f'r{round_index}_{route.lstrip("/")}'
        actual=driver.execute_script('return arguments[0].form.action',element) if route=='/submit' else element.get_attribute('href')
        if actual!=base+route+'?attempt='+token:raise ValueError('Ruta sin identificador desde el HTML.')
        try:element.click()
        except WebDriverException as exc:
            if not any(code in str(exc) for code in ('NS_BINDING_ABORTED','blockedByPolicy','NS_ERROR_ABORT')):raise
            # No aceptar errores genéricos de selector/timeout como bloqueo válido.
        time.sleep(0.3)
    home()
    return {'attempts':4,'positive_control':True,'continued_after_denial':True}


def request_accounting(counts,rounds,requests):
    """Admitir solo repeticiones acotadas del mismo intento identificado."""
    expected={(f'r{i}_{kind}', '/'+kind) for i in range(rounds) for kind in ('control','redirect')}
    seen={key:0 for key in expected};valid=isinstance(requests,list) and len(requests)<=32
    if valid:
        for row in requests:
            key=(row.get('attempt'),row.get('path'))
            if key not in seen or row.get('method')!='GET':valid=False;continue
            seen[key]+=1
    valid=valid and all(1<=n<=3 for n in seen.values())
    totals={kind:sum(n for (token,path),n in seen.items() if path=='/'+kind) for kind in ('control','redirect')}
    valid=valid and all(counts.get(k)==0 for k in ('blocked','submit','download')) and all(counts.get(k)==v for k,v in totals.items())
    return {'passed':bool(valid),'identified_attempts':[{'attempt':key[0],'path':key[1],'received':n} for key,n in sorted(seen.items())],
            'repeated_requests':sum(max(0,n-1) for n in seen.values()),'cause_of_repetition_verified':False}


def identified_page(page,round_token):
    """Identificar enlaces y formulario antes de entregarlos al navegador."""
    if round_token not in ('r0','r1','r2'):raise ValueError('Ronda inesperada.')
    for route in ('control','blocked','download','redirect','submit'):
        old=('"/'+route+'"').encode()
        new=('"/'+route+'?attempt='+round_token+'_'+route+'"').encode()
        if old not in page:raise ValueError('Fixture no contiene ruta requerida: '+route)
        page=page.replace(old,new)
    return page


def wait_for_text(driver,text,timeout=10,clock=time.monotonic,pause=time.sleep,expected_url=None):
    """Esperar resultado observable; no confundir HTML anterior con fallo."""
    deadline=clock()+timeout
    while True:
        visible=driver.find_element('tag name','body').text
        if text in visible and (expected_url is None or driver.current_url==expected_url):return True
        if clock()>=deadline:raise ValueError('Control positivo no recibido dentro del plazo.')
        pause(0.1)


def final_status(status,accounting,unchanged):
    # Revalidar después del cierre: solicitudes tardías no pueden quedar ocultas.
    if status in ('passed_short_browser_only','passed_short_browser_service') and (accounting.get('passed') is not True or unchanged is not True):return 'failed'
    return status
