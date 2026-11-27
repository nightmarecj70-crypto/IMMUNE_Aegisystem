"""Panel CLI y trabajos en segundo plano. Todas las entradas son locales."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
from .engine import evaluate
from .code_structure_current import analyze_structure
from .code_structure import assess_evidence
from .filters import inspect
from .runtime import bounded_run, harden, sandbox_argv, sandbox_probe
from .slm import analyze
from .storage import Store, read_bounded, digest, host_key
from .quarantine import quarantine, restore, purge


def output(value):
    # JSON escapa controles de terminal de documentos y modelos no confiables.
    print(json.dumps(value,ensure_ascii=True,indent=2))


def parser():
    p=argparse.ArgumentParser(description='IMMUNE Local: prototipo Linux; no certifica seguridad')
    p.add_argument('--state',default=str(Path.home()/'.local/share/immune-local'))
    sub=p.add_subparsers(dest='command',required=True)
    for name in ('init','status','jobs','hypotheses','inventory','prune'):
        child=sub.add_parser(name)
        if name in ('jobs','hypotheses','inventory'):
            child.add_argument('--latest',action='store_true')
    code=sub.add_parser('review-code')
    code.add_argument('path')
    code.add_argument('--deep',action='store_true')
    code.add_argument('--config')
    scan=sub.add_parser('scan')
    scan.add_argument('path'); scan.add_argument('--kind',choices=['file','html','code'],default='file')
    scan.add_argument('--url',default=''); scan.add_argument('--clamav',action='store_true'); scan.add_argument('--deep',action='store_true')
    review=sub.add_parser('review-html')
    review.add_argument('path'); review.add_argument('--url',required=True)
    review.add_argument('--action',choices=['ask','cancel','sandbox'],default='ask')
    trust=sub.add_parser('trust')
    trust.add_argument('url');trust.add_argument('--hours',type=float,default=24);trust.add_argument('--fingerprint',default='')
    revoke=sub.add_parser('revoke');revoke.add_argument('url')
    signatures=sub.add_parser('signature-add');signatures.add_argument('sha256');signatures.add_argument('--source',required=True)
    worker=sub.add_parser('worker');worker.add_argument('--once',action='store_true');worker.add_argument('--config',default=os.environ.get('IMMUNE_SLM_CONFIG'))
    candidate=sub.add_parser('review-hypothesis');candidate.add_argument('id',type=int);candidate.add_argument('status',choices=['reviewed','rejected'])
    q=sub.add_parser('quarantine');q.add_argument('name')
    r=sub.add_parser('restore');r.add_argument('id')
    delete=sub.add_parser('purge');delete.add_argument('id');delete.add_argument('--confirm-id',required=True)
    return p


def work(store,config,once):
    with open(store.root/'worker.lock','a') as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('Ya hay un worker en este estado')
        # El proceso anterior no terminó estos trabajos: nunca fingir un resultado.
        with store.db:
            store.db.execute("UPDATE jobs SET status='interrupted',text=NULL,result=? WHERE status='running'",
                             (json.dumps({'status':'interrupted','reason':'Worker anterior interrumpido'}),))
        while True:
            job=store.claim()
            if job:
                result=analyze(job['text'],config)
                store.finish(job,result)
                output({'job_id':job['id'],'result':result})
            if once:
                return
            time.sleep(0.5)


def main(argv=None):
    args=parser().parse_args(argv)
    store=None
    try:
        os.umask(0o077)
        protection=harden()
        store=Store(args.state)
        if args.command=='init':
            output({'database':str(store.path),'version':'0.8.0','self_defense':protection})
        elif args.command=='status':
            output({'self_defense':protection,'sandbox':sandbox_probe(),
                    'clamscan_installed':Path('/usr/bin/clamscan').is_file(),
                    'jobs':dict(store.db.execute('SELECT status,count(*) FROM jobs GROUP BY status').fetchall()),
                    'capability':'on_demand_local_analysis','zero_day_detection_validated':False})
        elif args.command=='review-code':
            data=read_bounded(args.path)
            if len(data)>12000:raise ValueError("review-code admite como máximo 12000 bytes")
            text=data.decode('utf-8','replace')
            structure=analyze_structure(text)
            model=analyze(text,args.config) if args.deep else {'status':'not_run'}
            output({'structure':structure,'slm':model,'evidence':assess_evidence(text,model,structure),
                    'active_rules_changed':False,'persisted_as_hypothesis':False})
        elif args.command=='scan':
            output(evaluate(store,read_bounded(args.path),args.kind,args.url,args.clamav,args.deep))
        elif args.command=='review-html':
            data=read_bounded(args.path)
            report=evaluate(store,data,'html',args.url)
            output(report)
            action=args.action
            if action=='ask':
                action='sandbox' if input('¿Inspeccionar la copia en sandbox sin red? [s/N] ').strip().lower()=='s' else 'cancel'
            if action=='sandbox':
                with tempfile.TemporaryDirectory(prefix='immune-review-') as temp:
                    snapshot=Path(temp)/'snapshot.html'
                    snapshot.write_bytes(data)
                    # Revisión de texto, sin JavaScript ni navegación externa.
                    code, text=bounded_run(sandbox_argv(['/usr/bin/head','-c','4096','/input/snapshot.html'],[(snapshot,'/input/snapshot.html')]))
                    output({'sandbox_exit_code':code,'snapshot_excerpt':text,'network':'unshared' if code==0 else 'not_verified',
                            'scope':'text_snapshot_no_javascript','website_opened':False})
                    return 0 if code==0 else 1
            else:
                output({'action':'cancelled','website_opened':False})
        elif args.command=='trust':
            store.trust(args.url,args.hours,args.fingerprint)
            output({'origin':host_key(args.url),'expires_hours':args.hours,'filters_still_enabled':True})
        elif args.command=='revoke':
            with store.db:store.db.execute('DELETE FROM trust WHERE origin=?',(host_key(args.url),))
            output({'revoked':host_key(args.url)})
        elif args.command=='signature-add':
            store.signature(args.sha256,args.source)
            output({'status':'added','provenance':'operator_asserted_not_independently_verified'})
        elif args.command=='worker':
            work(store,args.config,args.once)
        elif args.command in ('jobs','hypotheses','inventory'):
            table={'jobs':'jobs','hypotheses':'hypotheses','inventory':'quarantine'}[args.command]
            columns='id,at,status,sha256,result' if table=='jobs' else '*'
            suffix=' ORDER BY id DESC LIMIT 1' if args.latest else ' ORDER BY id'
            rows=[dict(row) for row in store.db.execute(f'SELECT {columns} FROM {table}'+suffix)]
            for row in rows:
                for key in ('result','content'):
                    if isinstance(row.get(key),str):
                        try: row[key]=json.loads(row[key])
                        except ValueError: pass
            output(rows)
        elif args.command=='prune':
            with store.db:
                store.db.execute("DELETE FROM jobs WHERE status NOT IN ('queued','running')")
                store.db.execute("DELETE FROM hypotheses WHERE status IN ('reviewed','rejected')")
            output({'finished_history_removed':True})
        elif args.command=='review-hypothesis':
            with store.db:
                cur=store.db.execute('UPDATE hypotheses SET status=? WHERE id=?',(args.status,args.id))
            if not cur.rowcount:raise ValueError('No existe esa hipótesis')
            output({'id':args.id,'status':args.status,'active_rules_changed':False})
        elif args.command=='quarantine':
            output(quarantine(store,args.name))
        elif args.command=='restore':
            output(restore(store,args.id))
        elif args.command=='purge':
            output(purge(store,args.id,args.confirm_id))
        return 0
    except (OSError,ValueError,RuntimeError,sqlite3.Error,TimeoutError) as exc:
        output({'status':'error','detail':str(exc)})
        return 1
    except KeyboardInterrupt:
        return 130
    finally:
        if store:store.close()
