"""Preparación36: motores combinados y latido del broker, alcance explícito."""
import pwd
from pathlib import Path
from . import integrated_lab
from .service_broker import call

def broker_status():
    response=call(Path('/run/immune-lab32/broker.sock'),{'command':'status'},pwd.getpwnam('immune32').pw_uid)
    if not response.get('ok'):raise ValueError('Broker no disponible/autorizado.')
    data=response['result']
    return {'responsive':True,'sandbox_available':data.get('sandbox_probe',{}).get('available') is True,'service_uid':data.get('service_uid')}

def summarize(report,before,after):
    engines=report.get('status')=='completed_requested_fixtures' and report.get('code_unchanged') is True
    broker=all(x.get('responsive') is True and x.get('sandbox_available') is True for x in (before,after))
    return {'stage':'master_step_36_short_stack','status':'short_scope_completed' if engines and broker else 'blocked_or_partial',
      'engines_report':report,'broker_before':before,'broker_after':after,
      'actual_browser_exercised':False,'continuous_service_workload':False,'forty_eight_hours_completed':False,
      'external_evaluation_pending':True,'commercial_release_ready':False,
      'limitation':'Prueba corta AST/HTML offline/caché y motores locales, con consulta de broker antes/después. No navegación real, carga continua del servicio ni48h. Solo fixtures benignos. No valida razonamiento SLM, fugas, temperatura del host ni eficacia comercial.'}
