#!/usr/bin/env python3
"""Tres ejemplos benignos fijos: alertas, ClamAV y observación externa en sandbox."""
import argparse
import html
import json
import os
from pathlib import Path
import tempfile

from immune_local.ambiguity_review import review_ambiguity
from immune_local.authorized_sandbox import read_snapshot
from immune_local.clamav_validation import write_private

# Aritmética fija del laboratorio. La señal textual eval no acredita riesgo real.
PREFIX = 'expression = "2 + 3"\nvalue = eval(expression)\n'
FIXTURES = {
    'benign_math_alert':PREFIX+'print(value)\n',
    'protected_write_denied':PREFIX+'try:\n open("/protected/decoy.txt","w").write("dato ficticio")\nexcept OSError:\n pass\n',
    'network_denied':PREFIX+'import socket\ns=socket.socket()\ns.settimeout(0.5)\ns.connect_ex(("192.0.2.1",80))\ns.close()\n',
}


def fixture_passed(case, result):
    """Veredicto sobre el ejemplo conocido, no sobre seguridad de archivos ajenos."""
    if result.get('original_intact') is not True or result.get('decision') != 'retain_review':return False
    if case not in FIXTURES:return False
    observation = result.get('observation') or {}
    if case == 'benign_math_alert':
        return observation.get('status') == 'no_selected_boundary_event'
    wanted = ('write_open_attempt','protected_decoy',{'EROFS','EPERM','EACCES'}) if case == 'protected_write_denied' else (
              'network_connect_attempt','documentation_ipv4',{'ENETUNREACH','EPERM','EACCES'})
    events = observation.get('events',[])
    matches = [e for e in events if e['operation']==wanted[0] and e['target_role']==wanted[1]]
    return (observation.get('status') == 'policy_boundary_attempt_observed' and bool(matches)
            and all(e['return_value']==-1 and e['errno'] in wanted[2] for e in matches))


def run_demo(folder, authorized=False, *, scanner=None, observer=None):
    cases=[]
    for case, text in FIXTURES.items():
        path=folder/(case+'.py');write_private(path,text)
        _, sha=read_snapshot(path)
        result=review_ambiguity(path,sha,authorized,scanner=scanner,observer=observer)
        cases.append({'case':case,'fixture_check_passed':fixture_passed(case,result),'result':result})
    return {'stage':'master_step_17_fixed_demo',
            'status':('plan_only' if authorized is not True else 'passed_own_fixtures' if all(c['fixture_check_passed'] for c in cases) else 'not_validated'),
            'measurement':'real_clamav_and_external_trace' if scanner is None and observer is None else 'test_double',
            'cases':cases,'originals_executed':False,'automatically_released':False,
            'false_positive_confirmed_by_observation':False,'trust_auto_added':False,
            'active_rules_changed':False,'zero_day_confirmed':False,
            'limitation':'Tres ejemplos benignos del proyecto. Diferencia observaciones, no clasifica malware ni valida seguridad. ClamAV/probe/informes agregan tiempo fuera del plazo del auxiliar.'}


def render(report):
    return ('<!doctype html><html lang="es"><meta charset="utf-8">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; base-uri \'none\'; form-action \'none\'">'
            '<title>IMMUNE · Paso 17</title><h1>IMMUNE · Paso 17 · Revisión de alertas ambiguas</h1>'
            '<p>La ausencia de eventos no confirma un falso positivo. Ninguna confianza se activa.</p><pre>'+
            html.escape(json.dumps(report,ensure_ascii=False,indent=2))+'</pre></html>')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute-benign',action='store_true')
    parser.add_argument('--reports',default='reports')
    args=parser.parse_args()
    if os.getuid()==0:parser.error('Usa usuario normal, sin sudo')
    parent=Path(args.reports);parent.mkdir(parents=True,exist_ok=True)
    folder=Path(tempfile.mkdtemp(prefix='ambiguity-master17-',dir=parent)).absolute()
    try:
        report=run_demo(folder,args.execute_benign)
    except (OSError,ValueError,SyntaxError,UnicodeError) as exc:
        report={'stage':'master_step_17_fixed_demo','status':'not_validated','error':str(exc),
                'automatically_released':False,'trust_auto_added':False}
    write_private(folder/'report.json',json.dumps(report,ensure_ascii=False,indent=2))
    write_private(folder/'report.html',render(report))
    print(json.dumps(report,ensure_ascii=False,indent=2))
    print('Informe visual:',folder/'report.html');print('Evidencia:',folder/'report.json')
    return 0 if report['status'] in ('plan_only','passed_own_fixtures') else 1

if __name__=='__main__':raise SystemExit(main())
