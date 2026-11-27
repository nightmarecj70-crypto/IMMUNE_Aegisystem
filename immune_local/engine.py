"""Coordinación local: filtros, motor opcional y cola de análisis profundo."""
from .filters import inspect
from .clamav import ClamAVScanner


def evaluate(store, data, kind='file', url='', clamav=False, deep=False, scanner=None):
    report = inspect(data,kind,url,store)
    if clamav:
        scan = (scanner or ClamAVScanner()).scan(data)
        report['antivirus'] = scan.to_dict()
        if scan.status=='matched':
            report['decision']='matched'
            report['repeat_prompt_suppressed']=False
        elif scan.status not in ('no_match',):
            report['decision']='incomplete'
            report['repeat_prompt_suppressed']=False
    # Una coincidencia definida ya tiene respuesta; el SLM solo recibe lo incierto.
    if deep and report['decision'] not in ('matched','hash_match') and not report['repeat_prompt_suppressed']:
        report['job_id'] = store.enqueue(data)
        report['deep_status'] = 'queued'
    store.event('scan',{'sha256':report['sha256'],'decision':report['decision'],
                        'signal_codes':report['signal_codes']})
    return report
