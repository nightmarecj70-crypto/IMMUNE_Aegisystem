"""Medir la caché local; 5 ms es un objetivo medido, no una garantía térmica."""
import argparse
import hashlib
import html
import json
import math
from pathlib import Path
import platform
import tempfile
import time
from immune_local.storage import Store
from immune_local.result_cache import ResultCache, metadata, policy_key, review_cached
from immune_local.code_structure import analyze_structure


def timings(samples):
    ordered=sorted(samples)
    percentile=lambda p:ordered[max(0,math.ceil(p*len(ordered))-1)]
    return {'count':len(ordered),'p50_ms':round(percentile(.5),6),
            'p95_ms':round(percentile(.95),6),'p99_ms':round(percentile(.99),6),
            'max_ms':round(max(ordered),6),'under_5ms':sum(v<5 for v in ordered),
            'all_under_5ms_this_run':all(v<5 for v in ordered)}


def benchmark(iterations=500):
    if type(iterations) is not int or not 100<=iterations<=2000:raise ValueError('De 100 a 2000 consultas')
    with tempfile.TemporaryDirectory(prefix='immune-cache-bench-') as temp:
        start=time.perf_counter();store=Store(Path(temp)/'state');cache=None
        try:
            cache=ResultCache(store);startup=(time.perf_counter()-start)*1000
            policy=policy_key();meta=metadata(analyze_structure('value = 2 + 3'))
            keys=[hashlib.sha256(str(i).encode()).hexdigest() for i in range(250)]
            written=sum(cache.put(key,policy,meta) for key in keys)
            if written!=250:raise RuntimeError('No se prepararon las 250 entradas; benchmark incompleto')
            cache.close();cache=ResultCache(store)
            start=time.perf_counter();value=cache.get(keys[0],policy);first=(time.perf_counter()-start)*1000
            if value is None:raise RuntimeError('La primera consulta no recuperó la entrada')
            samples=[];misses=0
            for n in range(iterations):
                start=time.perf_counter();value=cache.get(keys[n%len(keys)],policy)
                samples.append((time.perf_counter()-start)*1000)
                misses+=value is None
            data=b'def sum_values(a,b):\n    return a+b\n'
            start=time.perf_counter();review_cached(store,cache,data);initial=(time.perf_counter()-start)*1000
            warm=[];hits=0
            for _ in range(30):
                start=time.perf_counter();result=review_cached(store,cache,data)
                warm.append((time.perf_counter()-start)*1000);hits+=result['cache_hit']
            return {'stage':'local_cache_measurement','python':platform.python_version(),
                    'system':platform.system(),'sqlite_rows_seeded':written,'query_misses':misses,
                    'initialization_ms':round(startup,6),'first_query_after_reopen_ms':round(first,6),
                    'warm_lookup':timings(samples),'first_review_ms':round(initial,6),
                    'warm_review_including_filters_hashes_audit':timings(warm),'warm_review_hits':hits,
                    'cache':cache.stats(),'temperature_measured':False,'slm_run':False,
                    'guaranteed_under_5ms':False,'policy_sha256':policy,
                    'limitation':'Consultas de proceso local con SO potencialmente en caché; no caché fría de disco, ni navegación continua, ni medición térmica. SQLite y el planificador pueden exceder 5 ms.'}
        finally:
            if cache:cache.close()
            store.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--iterations',type=int,default=500)
    args=parser.parse_args()
    report=benchmark(args.iterations)
    root=Path(__file__).parent/'reports';root.mkdir(exist_ok=True)
    folder=Path(tempfile.mkdtemp(prefix='cache-',dir=root))
    text=json.dumps(report,ensure_ascii=True,indent=2)
    (folder/'report.json').write_text(text)
    (folder/'report.html').write_text('<!doctype html><meta charset="utf-8"><title>IMMUNE · caché</title><h1>Medición local de caché</h1><p>5 ms es un objetivo; no una garantía ni una medición de temperatura.</p><pre>'+html.escape(text)+'</pre>',encoding='utf-8')
    print(text);print('Informe: '+str(folder/'report.html'))
    return 0

if __name__=='__main__':raise SystemExit(main())
