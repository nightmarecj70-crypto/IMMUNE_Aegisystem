"""Medición SQLite local con eventos ficticios y bases nuevas."""
import json
import sqlite3
import time
from .storage import Store


def stats(values):
    values=sorted(values)
    return {'count':len(values),'p50_ms':round(values[len(values)//2],4),
            'p95_ms':round(values[min(len(values)-1,int(len(values)*.95))],4),'max_ms':round(values[-1],4)}


def measure(root):
    reports={}
    for name in ('previous_sql_reference','current_batched'):
        store=Store(root/name)
        try:
            statements=[];store.db.set_trace_callback(statements.append)
            started=time.perf_counter();durations=[]
            if name=='previous_sql_reference':
                # SQL anterior reproducido, sin importar otra versión del núcleo.
                for index in range(96):
                    began=time.perf_counter()
                    with store.db:
                        store.db.execute('INSERT INTO events(at,kind,data) VALUES(?,?,?)',
                                         (time.time(),'synthetic',json.dumps({'index':index})))
                        store.db.execute('DELETE FROM events WHERE id NOT IN '
                                         '(SELECT id FROM events ORDER BY id DESC LIMIT 2000)')
                    durations.append((time.perf_counter()-began)*1000)
            else:
                for start in range(0,96,32):
                    began=time.perf_counter()
                    store.event_many([('synthetic',{'index':i}) for i in range(start,start+32)])
                    durations.append((time.perf_counter()-began)*1000)
            elapsed=time.perf_counter()-started
            commits=sum(s.strip().upper()=='COMMIT' for s in statements)
            store.db.set_trace_callback(None)
            rows=store.db.execute('SELECT data FROM events ORDER BY id').fetchall()
            exact=[json.loads(r[0])['index'] for r in rows]==list(range(96))
            reads=[];changes=store.db.total_changes
            for _ in range(200):
                began=time.perf_counter();store.db.execute('SELECT data FROM events WHERE id=48').fetchone()
                reads.append((time.perf_counter()-began)*1000)
            reports[name]={'events':len(rows),'content_exact':exact,'commits_observed':commits,
                'elapsed_seconds':round(elapsed,6),'call_latency':stats(durations),
                'events_per_call':1 if name=='previous_sql_reference' else 32,
                'warm_lookup':stats(reads),'reads_added_changes':store.db.total_changes-changes}
            if name=='current_batched':
                connection=sqlite3.connect(store.path,timeout=.05)
                try:
                    store.db.execute('BEGIN IMMEDIATE')
                    read_ok=connection.execute('SELECT count(*) FROM events').fetchone()[0]==96
                    busy=False;began=time.perf_counter()
                    try:connection.execute("INSERT INTO events(at,kind,data) VALUES(0,'lock_test','{}')")
                    except sqlite3.OperationalError as error:
                        if 'locked' not in str(error).lower():raise
                        busy=True
                    finally:connection.rollback();store.db.rollback()
                    reports['contention']={'reader_during_write':read_ok,
                        'competing_writer_busy_observed':busy,'elapsed_ms':round((time.perf_counter()-began)*1000,4),
                        'requested_busy_timeout_ms':50}
                finally:connection.close()
                reports['settings']={key:store.db.execute('PRAGMA '+key).fetchone()[0]
                    for key in ('journal_mode','synchronous','cache_size','busy_timeout','wal_autocheckpoint')}
                reports['quick_check']=store.db.execute('PRAGMA quick_check').fetchone()[0]
                reports['query_plan']=[r[3] for r in store.db.execute(
                    "EXPLAIN QUERY PLAN SELECT id FROM jobs WHERE sha256=? AND status IN ('queued','running')",('0'*64,))]
        finally:store.close()
    passed=(all(reports[k]['content_exact'] and reports[k]['reads_added_changes']==0
                for k in ('previous_sql_reference','current_batched'))
            and reports['previous_sql_reference']['commits_observed']==96
            and reports['current_batched']['commits_observed']==3
            and reports['contention']['reader_during_write']
            and reports['contention']['competing_writer_busy_observed'] and reports['quick_check']=='ok')
    return {'stage':'master_step_23_sqlite_local_measurement',
            'status':'measurement_completed' if passed else 'checks_failed','checks_passed':passed,
            **reports,'slow_disk_tested':False,'physical_writes_measured':False,
            'cold_disk_cache_verified':False,'temperature_measured':False,
            'slm_run':False,'active_rules_changed':False,'existing_user_state_modified':False,
            'limitation':'Bases nuevas y eventos ficticios, con posible caché del SO. Agrupar 32 eventos '
            'ya disponibles reduce commits; no representa cada llamada individual ni garantiza latencia '
            'o velocidad en HDD/eMMC. No mide escrituras físicas ni fallos eléctricos.'}
