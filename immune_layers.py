"""Capas optativas del Paso 9; el CLI y las referencias del Paso 8 permanecen intactos."""
import argparse
import json
import os
from pathlib import Path
import sqlite3
from immune_local.storage import Store, read_bounded, host_key
from immune_local.runtime import harden
from immune_local.result_cache import ResultCache, review_cached, approve_snapshot
from immune_local.detonation_lab import observe_benign, CASES


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--state',default=str(Path.home()/'.local/share/immune-layers-lab'))
    sub=parser.add_subparsers(dest='command',required=True)
    review=sub.add_parser('review-cached');review.add_argument('path');review.add_argument('--url',default='');review.add_argument('--kind',choices=['code','html','file'],default='code')
    trust=sub.add_parser('approve-snapshot');trust.add_argument('url');trust.add_argument('path');trust.add_argument('--hours',type=float,default=1)
    trust.add_argument('--confirm',action='store_true')
    revoke=sub.add_parser('revoke');revoke.add_argument('url')
    sub.add_parser('cache-status')
    observe=sub.add_parser('observe-lab');observe.add_argument('case',choices=CASES);observe.add_argument('--execute-benign',action='store_true')
    args=parser.parse_args(argv)
    store=cache=None
    try:
        os.umask(0o077);harden();store=Store(args.state)
        if args.command=='review-cached':
            cache=ResultCache(store)
            report=review_cached(store,cache,read_bounded(args.path),args.url,kind=args.kind)
        elif args.command=='cache-status':
            cache=ResultCache(store);report=cache.stats()
        elif args.command=='approve-snapshot':
            if not args.confirm:raise ValueError('La aprobación requiere --confirm; no declara seguridad del sitio')
            report=approve_snapshot(store,args.url,read_bounded(args.path),args.hours)
        elif args.command=='revoke':
            with store.db:store.db.execute('DELETE FROM trust WHERE origin=?',(host_key(args.url),))
            store.event('trust_revoked',{'origin':host_key(args.url)})
            report={'revoked':host_key(args.url)}
        else:report=observe_benign(store,args.case,args.execute_benign)
        report['layers_version']='0.9.0'
        print(json.dumps(report,ensure_ascii=True,indent=2))
        if report.get('status') in {'unavailable','inconclusive','containment_failed'}:return 2
        return 0
    except (OSError,ValueError,RuntimeError,sqlite3.Error) as exc:
        print(json.dumps({'status':'error','reason':str(exc)},ensure_ascii=True));return 1
    except KeyboardInterrupt:return 130
    finally:
        if cache:cache.close()
        if store:store.close()

if __name__=='__main__':raise SystemExit(main())
