#!/usr/bin/env python3
"""Memoria persistente de aprobación explícita, con cambios, revocación y TTL real."""
import argparse
import hashlib
import html
import json
import os
from pathlib import Path
import tempfile
import time

from immune_local.clamav_validation import write_private
from immune_local.snapshot_trust import SnapshotTrust
from immune_local.storage import Store

URL='https://study.example.invalid/guide'
CONTROL=b'<html><body><h1>Guia ficticia</h1><p>Horario de estudio.</p></body></html>'
CHANGED=CONTROL.replace(b'Horario de estudio.',b'Horario actualizado.')
ALERT=b'<html><body>Send me your password</body></html>'


def run_demo(folder,approved=False):
    root=Path(folder)/'state';store=Store(root);memory=SnapshotTrust(store)
    try:
        report={'stage':'master_step_18_snapshot_trust_demo','status':'plan_only',
                'steps':{'before':memory.review(URL,CONTROL)},'url_declared':URL,
                'source':'fixed_fictitious_html','network_requested':False,'samples_executed':False,
                'automatic_domain_whitelist':False,'active_rules_changed':False,'zero_day_confirmed':False,
                'limitation':'Snapshots ficticios, origen no autenticado y reloj local. No mide navegación ni eficacia de detección.'}
        if approved is not True:return report
        sha=hashlib.sha256(CONTROL).hexdigest()
        report['steps']['approval']=memory.approve(URL,CONTROL,sha,acknowledged=True,ttl=60)
        store.close();store=Store(root);memory=SnapshotTrust(store)
        steps=report['steps']
        steps['after_reopen']=memory.review(URL,CONTROL)
        steps['changed']=memory.review(URL,CHANGED)
        steps['alert']=memory.review(URL,ALERT)
        steps['other_resource']=memory.review(URL+'/other',CONTROL)
        steps['revocation']=memory.revoke(URL)
        steps['after_revoke']=memory.review(URL,CONTROL)
        # Expiración real y breve; no se simula reloj en el laboratorio.
        steps['short_approval']=memory.approve(URL,CONTROL,sha,acknowledged=True,ttl=1)
        time.sleep(1.1)
        steps['expired']=memory.review(URL,CONTROL)
        report['stats']=memory.stats()
        checks={
            'initial_not_approved':steps['before']['trust_status']=='not_approved',
            'persistent_match':steps['after_reopen']['trust_status']=='approval_match' and steps['after_reopen']['repeat_prompt_suppressed'],
            'changed_requires_review':steps['changed']['trust_status']=='content_changed' and not steps['changed']['repeat_prompt_suppressed'],
            'signals_not_suppressed':steps['alert']['trust_status']=='signals_detected' and not steps['alert']['repeat_prompt_suppressed'],
            'resource_scope':steps['other_resource']['trust_status']=='not_approved',
            'revoked':steps['after_revoke']['trust_status']=='not_approved',
            'expired':steps['expired']['trust_status']=='expired' and not steps['expired']['repeat_prompt_suppressed']}
        report['checks']=checks;report['status']='passed_own_fixtures' if all(checks.values()) else 'not_validated'
        return report
    finally:store.close()


def render(report):
    return ('<!doctype html><html lang="es"><meta charset="utf-8">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; base-uri \'none\'; form-action \'none\'">'
            '<title>IMMUNE · Paso 18</title><h1>IMMUNE · Paso 18 · Memoria de snapshots</h1>'
            '<p>Recordar una aprobación no autentica el sitio ni garantiza seguridad. Los filtros se revisan cada vez.</p><pre>'+
            html.escape(json.dumps(report,ensure_ascii=False,indent=2))+'</pre></html>')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--approve-reviewed',action='store_true',help='Aprobar explícitamente solo el control ficticio de este laboratorio')
    parser.add_argument('--reports',default='reports')
    args=parser.parse_args()
    if os.getuid()==0:parser.error('Ejecuta como usuario normal, sin sudo')
    parent=Path(args.reports);parent.mkdir(parents=True,exist_ok=True)
    folder=Path(tempfile.mkdtemp(prefix='snapshot-trust-master18-',dir=parent)).absolute()
    try:report=run_demo(folder,args.approve_reviewed)
    except (OSError,ValueError,UnicodeError) as exc:
        report={'stage':'master_step_18_snapshot_trust_demo','status':'not_validated','error':str(exc)}
    write_private(folder/'report.json',json.dumps(report,ensure_ascii=False,indent=2))
    write_private(folder/'report.html',render(report))
    print(json.dumps(report,ensure_ascii=False,indent=2))
    print('Informe visual:',folder/'report.html');print('Evidencia:',folder/'report.json')
    return 0 if report['status'] in ('plan_only','passed_own_fixtures') else 1

if __name__=='__main__':raise SystemExit(main())
