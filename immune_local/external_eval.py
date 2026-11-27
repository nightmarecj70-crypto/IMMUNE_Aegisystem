"""Precompromiso local de protocolo y predicciones; no autentica independencia."""
from . import blind_bench as bench

def protocol(value):
    bench.exact(value,('schema','curator','reserved_set','minimum_scored','scope','calibration_allowed'))
    if value['schema']!='immune-external35-v1' or value['scope']!='static_python_review_signals' or value['calibration_allowed'] is not False:raise ValueError('Protocolo incompatible.')
    for key in ('curator','reserved_set'):
        if type(value[key]) is not str or not 1<=len(value[key])<=200:raise ValueError('Curador/conjunto obligatorio.')
    if type(value['minimum_scored']) is not int or not 1<=value['minimum_scored']<=100:raise ValueError('Mínimo entre1 y100.')
    return value

def predict(public,rules):
    protocol(rules)
    predictions=bench.predict(public)
    receipt={'schema':'immune-receipt35-v1','protocol_sha256':bench.digest(bench.canonical(rules)),
      'prediction_sha256':bench.digest(bench.canonical(predictions)),'public_sha256':predictions['public_sha256']}
    return {'protocol':rules,'predictions':predictions,'receipt':receipt}

def evaluate(public,answers,bundle,receipt):
    bench.exact(bundle,('protocol','predictions','receipt'));rules=protocol(bundle['protocol'])
    bench.exact(receipt,('schema','protocol_sha256','prediction_sha256','public_sha256'))
    if receipt!=bundle['receipt'] or receipt['schema']!='immune-receipt35-v1':raise ValueError('Recibo distinto.')
    if receipt['protocol_sha256']!=bench.digest(bench.canonical(rules)) or receipt['prediction_sha256']!=bench.digest(bench.canonical(bundle['predictions'])):raise ValueError('Protocolo/predicciones cambiados.')
    if receipt['public_sha256']!=bench.digest(bench.canonical(public)):raise ValueError('Lote distinto.')
    report=bench.score(public,answers,bundle['predictions']);c=report['counts_conclusive_only']
    def ratio(a,b):return a/b if b else None
    report.update(stage='master_step_35_reserved_evaluation',protocol=rules,receipt=receipt,
      minimum_scored_met=report['scored']>=rules['minimum_scored'],
      metrics_conclusive_only={'precision_of_review_signal':ratio(c['tp'],c['tp']+c['fp']),
        'recall_of_review_labels':ratio(c['tp'],c['tp']+c['fn']),
        'false_alarm_fraction_controls':ratio(c['fp'],c['fp']+c['tn']),
        'excluded_fraction':ratio(len(report['excluded']),report['total'])},
      independent_curator_evidence_verified=False,commercial_release_ready=False,
      limitation=bench.LIMITATION+' Recibo local no demuestra fecha, ceguera o custodia externa; entregar antes de revelar etiquetas. Mínimo de casos es criterio del protocolo, no potencia estadística ni certificación comercial.')
    return report
