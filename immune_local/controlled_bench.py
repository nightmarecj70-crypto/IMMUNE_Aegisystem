"""Paso 19: contabilidad separada de señales, antivirus y denegaciones de fixtures."""
import hashlib
import json
import re
from pathlib import Path

from .ambiguity_review import summarize_observation
from .social_review import assess_request
from .storage import read_bounded

LIMITATION = ('Casos ficticios elegidos por el mismo proyecto, no prueba ciega ni independiente. '
              'Una señal pide revisión; retener copias no bloquea originales. '
              'Denegaciones de dos operaciones conocidas no estiman bloqueo de malware ni protección general. '
              'No se usa malware real, ni navegación real, ni se activa confianza o reglas.')


def validate_dataset(dataset):
    if type(dataset) is not dict or set(dataset)!={'dataset','label_source','cases'}:
        raise ValueError('Estructura del lote inválida')
    if (type(dataset['dataset']) is not str or not 1<=len(dataset['dataset'])<=100
            or dataset['label_source']!='project_synthetic_unverified'
            or type(dataset['cases']) is not list or not 1<=len(dataset['cases'])<=32):
        raise ValueError('Lote ficticio de 1 a 32 casos requerido')
    ids=set()
    for case in dataset['cases']:
        if type(case) is not dict or set(case)!={'id','label','html','url','reason'}:
            raise ValueError('Caso inválido')
        if any(type(case[k]) is not str for k in case):raise ValueError('Campos de texto requeridos')
        if not 1<=len(case['id'])<=40 or case['id'] in ids:raise ValueError('ID inválido o duplicado')
        ids.add(case['id'])
        if case['label'] not in ('review','control') or len(case['reason'])>500:
            raise ValueError('Etiqueta o motivo inválidos')
        # Solo URL declarada: validación sin solicitudes de red.
        assessed=assess_request(case['html'].encode('utf-8'),case['url'])
        from urllib.parse import urlsplit
        host=urlsplit(case['url']).hostname
        if not host or not host.endswith('.invalid') or not case['url'].startswith('https://'):
            raise ValueError('Usa orígenes HTTPS ficticios bajo .invalid')
    return dataset


def evaluate_social(dataset):
    validate_dataset(dataset)
    counts={key:0 for key in ('tp','fp','tn','fn')}; details=[]
    for case in dataset['cases']:
        assessment=assess_request(case['html'].encode('utf-8'),case['url'])
        signal=bool(assessment['signal_codes'])
        outcome=('tp' if signal else 'fn') if case['label']=='review' else ('fp' if signal else 'tn')
        counts[outcome]+=1
        details.append({'id':case['id'],'label':case['label'],'outcome':outcome,
                        'signal_codes':assessment['signal_codes'],'html_sha256':assessment['html_sha256'],
                        'source_origin_authenticated':False})
    return {'status':'measurement_completed','dataset':dataset['dataset'],
            'cases':len(details),'counts':counts,'details':details,
            'review_labels_with_signal':{'numerator':counts['tp'],'denominator':counts['tp']+counts['fn']},
            'control_labels_with_signal':{'numerator':counts['fp'],'denominator':counts['fp']+counts['tn']},
            'omissions':[d['id'] for d in details if d['outcome']=='fn'],
            'false_alarms':[d['id'] for d in details if d['outcome']=='fp'],
            'label_source':dataset['label_source'],'network_requested':False,'html_executed':False,
            'actual_browser_interception_measured':False}


def summarize_boundaries(report,fixtures):
    """Recalcular desde evidencia externa y hashes, no aceptar un passed declarado."""
    wanted={'protected_write_denied':('write_open_attempt','protected_decoy',{'EROFS','EPERM','EACCES'}),
            'network_denied':('network_connect_attempt','documentation_ipv4',{'ENETUNREACH','EPERM','EACCES'})}
    items=report.get('cases',[]) if type(report) is dict else []
    names=[c.get('case') for c in items if type(c) is dict] if type(items) is list else []
    shape_ok=type(items) is list and len(items)==3 and len(names)==3 and all(type(n) is str for n in names) and set(names)==set(fixtures)
    checks=[];observed=denied=0;control_valid=False
    for name in fixtures:
        candidates=[c for c in items if type(c) is dict and c.get('case')==name] if type(items) is list else []
        result=candidates[0].get('result',{}) if len(candidates)==1 else {}
        if type(result) is not dict:result={}
        sha=hashlib.sha256(fixtures[name].encode()).hexdigest()
        scan=result.get('scan',{})
        valid_scan=(type(scan) is dict and scan.get('sha256')==sha and scan.get('status')=='no_match'
                    and not scan.get('signature') and str(scan.get('version','')).startswith('ClamAV '))
        evidence=summarize_observation(result.get('execution'),sha)
        complete=(shape_ok and valid_scan and result.get('sha256')==sha
                  and result.get('original_intact') is True and result.get('sandbox_attempted') is True
                  and result.get('decision')=='retain_review'
                  and evidence['status']!='observation_inconclusive')
        verified=False
        if name in wanted:
            op,role,errors=wanted[name]
            matches=[e for e in evidence['events'] if e['operation']==op and e['target_role']==role]
            verified=(complete and evidence['status']=='policy_boundary_attempt_observed' and bool(matches)
                      and all(e['return_value']==-1 and e['errno'] in errors for e in matches))
            observed+=int(complete);denied+=int(verified)
        else:
            control_valid=complete and evidence['status']=='no_selected_boundary_event'
            verified=control_valid
        checks.append({'case':name,'evidence_status':evidence['status'],
                       'evidence_complete':bool(complete),'expected_fixture_verified':bool(verified)})
    return {'eligible_boundary_cases':2,'observed_boundary_cases':observed,
            'denied_boundary_cases':denied,'unscored_boundary_cases':2-observed,
            'denial_ratio_own_fixtures':{'numerator':denied,'denominator':2} if observed==2 else None,
            'control_validated':bool(control_valid),'checks':checks,
            'complete':bool(shape_ok and observed==2 and denied==2 and control_valid),
            'general_malware_block_rate':None,'basis':'external_selected_trace_of_known_benign_fixtures'}


def antivirus_metrics(report):
    """Separar integración EICAR de una supuesta eficacia antivirus general."""
    from .clamav_validation import EICAR, CONTROL, case_verdict
    cases=report.get('cases',[]) if type(report) is dict else []
    valid=(type(cases) is list and len(cases)==2
           and [c.get('case') for c in cases if type(c) is dict]==['control','eicar']
           and report.get('measurement')=='real_clamav')
    checks=[];versions=set()
    for name in ('control','eicar'):
        items=[c for c in cases if type(c) is dict and c.get('case')==name] if type(cases) is list else []
        item=items[0] if len(items)==1 else {};result=item.get('result',{})
        if type(result) is not dict:result={}
        scan=result.get('scan',{})
        if type(scan) is not dict:scan={}
        verdict,_=case_verdict(name,scan)
        ok=valid and verdict=='passed' and item.get('original_intact') is True
        if name=='control':
            ok=ok and result.get('decision')=='no_match_no_clearance' and result.get('retention') is None
        else:
            retained=result.get('retention',{});restored=item.get('restoration',{})
            if type(retained) is not dict:retained={}
            if type(restored) is not dict:restored={}
            ident=retained.get('id')
            ok=(ok and result.get('decision')=='signature_snapshot_retained'
                and type(ident) is str and re.fullmatch('[0-9a-f]{32}',ident) is not None
                and retained.get('status')=='snapshot_retained'
                and retained.get('sha256')==hashlib.sha256(EICAR).hexdigest()
                and restored.get('id')==ident and restored.get('status')=='restored_copy'
                and restored.get('retained_copy_preserved') is True and restored.get('executed') is False)
        versions.add(str(scan.get('version','')))
        checks.append({'case':name,'integration_verified':bool(ok)})
    return {'complete':bool(valid and all(c['integration_verified'] for c in checks) and len(versions)==1),
            'checks':checks,'general_malware_detection_rate':None,'original_blocking_measured':False}


def combined_status(social,av,boundaries):
    if not antivirus_metrics(av)['complete'] or not boundaries.get('complete'):
        return 'not_validated'
    return ('completed_with_detection_errors' if social['counts']['fp'] or social['counts']['fn']
            else 'completed_own_fixtures')


def load_dataset(path):
    path=Path(path)
    raw=read_bounded(path)
    if len(raw)>1048576:raise ValueError('Lote mayor de 1 MiB')
    return validate_dataset(json.loads(raw)),hashlib.sha256(raw).hexdigest()


def dataset_unchanged(path,expected_sha):
    try:return hashlib.sha256(read_bounded(Path(path))).hexdigest()==expected_sha
    except (OSError,ValueError):return False
