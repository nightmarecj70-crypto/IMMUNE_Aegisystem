"""Paso 25: limpieza de metadatos ficticios, sin tocar estados anteriores."""
import html
import json
from pathlib import Path
import tempfile
from immune_local.storage import Store,digest
from immune_local.result_cache import ResultCache,metadata
from immune_local.code_structure_current import analyze_structure


def evaluate(folder):
    store=Store(folder/'state');now=[100.]
    cache=ResultCache(store,max_rows=2,clock=lambda:now[0])
    policy='a'*64;meta=metadata(analyze_structure('x=1'));checks={}
    try:
        store.trust('https://lab.example.invalid')
        def put(name,ttl=3600):return cache.put(digest(name.encode()),policy,meta,ttl)
        def get(name):return cache.get(digest(name.encode()),policy)
        put('A');now[0]+=1;put('B')
        changes=cache.db.total_changes
        for _ in range(100):get('A')
        checks['hits_do_not_write']=cache.db.total_changes==changes
        put('C')
        checks['least_recent_B_removed']=get('B') is None
        checks['recent_A_kept']=get('A') is not None
        checks['new_C_kept']=get('C') is not None
        get('A');checks['recency_closed_successfully']=cache.close()
        cache=ResultCache(store,max_rows=2,clock=lambda:now[0]);put('D',ttl=1)
        checks['recency_survived_reopen']=get('A') is not None and get('C') is None
        now[0]+=2;put('E')
        checks['expired_D_removed']=get('D') is None
        checks['capacity_respected']=cache.stats()['rows']==2
        checks['trust_preserved']=store.trusted('https://lab.example.invalid') is not None
        report={'stage':'master_step_25_buffered_lru','status':'passed_own_fixtures' if all(checks.values()) else 'checks_failed',
            'checks':checks,'cache':cache.stats(),'samples_executed':False,'slm_run':False,
            'active_rules_changed':False,'trust_auto_added':False,'existing_user_state_modified':False,
            'physical_disk_size_bounded':False,'automatic_cleanup_trigger':'successful_put',
            'limitation':'LRU de metadatos con recencia diferida por instancia. La recencia se confirma '
            'al insertar o cerrar; un cierre forzado/ocupado puede perderla. No hay orden global exacto '
            'entre procesos, limpieza periódica en reposo ni límite físico de SQLite/WAL. No borra muestras, '
            'confianza ni hipótesis. Ejemplos ficticios, no protección real.'}
        report['final_close_recency_saved']=cache.close()
        if not report['final_close_recency_saved']:report['status']='checks_failed'
        return report
    finally:cache.close();store.close()


def main():
    parent=Path(__file__).resolve().parent/'reports';parent.mkdir(exist_ok=True)
    folder=Path(tempfile.mkdtemp(prefix='lru-master25-',dir=parent))
    try:report=evaluate(folder)
    except Exception as error:report={'stage':'master_step_25_buffered_lru','status':'failed','error':str(error)}
    text=json.dumps(report,ensure_ascii=False,indent=2)
    (folder/'report.json').write_text(text,encoding='utf-8')
    (folder/'report.html').write_text('<meta charset="utf-8"><h1>IMMUNE · Paso 25 · LRU</h1>'
        '<p>Limpieza de metadatos de caché, no de archivos del usuario.</p><pre>'+html.escape(text)+'</pre>',encoding='utf-8')
    print(text);print('Informe visual:',folder/'report.html')
    return 0 if report['status']=='passed_own_fixtures' else 1

if __name__=='__main__':raise SystemExit(main())
