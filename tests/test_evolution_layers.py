"""Regresiones de caché y observación; ninguna muestra externa se ejecuta."""
import copy
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from immune_local.storage import Store, digest
from immune_local.result_cache import ResultCache, metadata, review_cached, approve_snapshot, policy_key
from immune_local.code_structure import analyze_structure
from immune_local import detonation_lab as lab
from lab_cache_benchmark import timings

class CacheTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.store=Store(Path(self.temp.name)/'state')
        self.now=100.;self.cache=ResultCache(self.store,max_rows=3,clock=lambda:self.now)
        self.sha=digest(b'body');self.policy='a'*64;self.meta=metadata(analyze_structure('x=1'))
    def tearDown(self):self.cache.close();self.store.close();self.temp.cleanup()
    def test_roundtrip_persists(self):
        self.cache.put(self.sha,self.policy,self.meta)
        self.cache.close();self.cache=ResultCache(self.store,clock=lambda:self.now)
        self.assertEqual(self.cache.get(self.sha,self.policy),self.meta)
    def test_expiry(self):
        self.cache.put(self.sha,self.policy,self.meta,ttl=10);self.now=110
        self.assertIsNone(self.cache.get(self.sha,self.policy))
    def test_clock_rollback_misses(self):
        self.cache.put(self.sha,self.policy,self.meta);self.now=99
        self.assertIsNone(self.cache.get(self.sha,self.policy))
    def test_content_and_policy_change_miss(self):
        self.cache.put(self.sha,self.policy,self.meta)
        self.assertIsNone(self.cache.get(digest(b'new'),self.policy))
        self.assertIsNone(self.cache.get(self.sha,'b'*64))
    def test_bounded_fifo(self):
        for i in range(5):
            self.now+=1;self.cache.put(digest(str(i).encode()),self.policy,self.meta)
        self.assertEqual(self.cache.stats()['rows'],3)
        self.assertIsNone(self.cache.get(digest(b'0'),self.policy))
    def test_hits_do_not_write(self):
        self.cache.put(self.sha,self.policy,self.meta);before=self.cache.db.total_changes
        for _ in range(10):self.cache.get(self.sha,self.policy)
        self.assertEqual(before,self.cache.db.total_changes)
    def test_corrupt_payload_recomputed(self):
        data=b'x=1';review_cached(self.store,self.cache,data)
        with self.cache.db:self.cache.db.execute("UPDATE analysis_cache_v1 SET payload='not json'")
        self.assertFalse(review_cached(self.store,self.cache,data)['cache_hit'])
    def test_semantically_invalid_payload_misses(self):
        broken=dict(self.meta,status='review')
        with self.assertRaises(ValueError):self.cache.put(self.sha,self.policy,broken)
    def test_infinite_ttl_rejected(self):
        for ttl in (float('nan'),float('inf'),0,86401,True):
            with self.assertRaises(ValueError):self.cache.put(self.sha,self.policy,self.meta,ttl)
    def test_oversized_metadata_not_stored(self):
        result=metadata(analyze_structure('eval(x)\n'*500))
        self.assertFalse(self.cache.put(self.sha,self.policy,result))
    def test_cache_hit_avoids_ast(self):
        data=b'x=1';review_cached(self.store,self.cache,data)
        with patch('immune_local.code_structure.analyze_structure',side_effect=AssertionError('must not run')) as fn:
            result=review_cached(self.store,self.cache,data,analyzer=fn)
        self.assertTrue(result['cache_hit'])
    def test_added_signature_overrides_hit(self):
        data=b'x=1';review_cached(self.store,self.cache,data)
        self.store.signature(digest(data),'benign signature test')
        result=review_cached(self.store,self.cache,data)
        self.assertTrue(result['cache_hit']);self.assertEqual(result['decision'],'hash_match')
    def test_approved_origin_does_not_hide_changed_content(self):
        approve_snapshot(self.store,'https://pinterest.com',b'x=1')
        result=review_cached(self.store,self.cache,b'eval(payload)','https://pinterest.com')
        self.assertEqual(result['decision'],'review')
        self.assertIn('approved_content_changed',result['quick']['signal_codes'])
    def test_trust_exact_origin_only(self):
        approve_snapshot(self.store,'https://pinterest.com',b'hello')
        self.assertIsNone(self.store.trusted('http://pinterest.com'))
        self.assertIsNone(self.store.trusted('https://www.pinterest.com'))
    def test_trust_not_automatic_on_control(self):
        review_cached(self.store,self.cache,b'x=1','https://example.invalid')
        self.assertEqual(self.store.db.execute('SELECT count(*) FROM trust').fetchone()[0],0)
    def test_https_and_finite_approval_required(self):
        for url,hours in [('http://example.invalid',1),('https://example.invalid',float('nan'))]:
            with self.assertRaises(ValueError):approve_snapshot(self.store,url,b'x',hours)
    def test_busy_cache_write_returns_false(self):
        self.store.db.execute('BEGIN IMMEDIATE')
        try:self.assertFalse(self.cache.put(self.sha,self.policy,self.meta))
        finally:self.store.db.rollback()
    def test_cache_connection_does_not_change_core_timeout(self):
        self.assertEqual(self.store.db.execute('PRAGMA busy_timeout').fetchone()[0],5000)
        self.assertEqual(self.cache.db.execute('PRAGMA busy_timeout').fetchone()[0],2)
    def test_payload_has_no_source_expressions(self):
        secret='payload_private_name'
        result=metadata(analyze_structure('eval('+secret+')'))
        self.assertNotIn(secret,json.dumps(result));self.assertNotIn('expression',result)
    def test_html_cache_scoped_by_origin_and_kind(self):
        data=b'<form action="https://a.invalid/login"><input type="password"></form>'
        first=review_cached(self.store,self.cache,data,'https://a.invalid',kind='html')
        same=review_cached(self.store,self.cache,data,'https://a.invalid',kind='html')
        changed=review_cached(self.store,self.cache,data,'https://b.invalid',kind='html')
        other=review_cached(self.store,self.cache,data,'https://a.invalid',kind='file')
        self.assertTrue(same['cache_hit']);self.assertFalse(changed['cache_hit']);self.assertFalse(other['cache_hit'])
        self.assertNotIn('password_cross_origin',first['structure_metadata']['signal_codes'])
        self.assertIn('password_cross_origin',changed['structure_metadata']['signal_codes'])
    def test_html_signal_survives_approval_and_cache(self):
        data=b'<form action="http://b.invalid"><input type="password"></form>'
        approve_snapshot(self.store,'https://a.invalid',data)
        review_cached(self.store,self.cache,data,'https://a.invalid',kind='html')
        result=review_cached(self.store,self.cache,data,'https://a.invalid',kind='html')
        self.assertTrue(result['cache_hit']);self.assertEqual(result['decision'],'review')
        self.assertFalse(result['quick']['repeat_prompt_suppressed'])
    def test_cached_layers_never_launch_observer_or_slm(self):
        with patch.object(lab,'bounded_run') as run:
            review_cached(self.store,self.cache,b'eval(payload)')
            run.assert_not_called()
    def test_latency_report_honest_when_slow(self):
        result=timings([.1,.2,7])
        self.assertFalse(result['all_under_5ms_this_run']);self.assertEqual(result['max_ms'],7)

class ObservationTests(unittest.TestCase):
    def completion(self,case):return json.dumps({'case':case,'completed':True})
    def test_blocked_write_from_trace(self):
        trace='123 openat(AT_FDCWD, "/protected/immune-decoy.txt", O_WRONLY|O_TRUNC) = -1 EROFS (Read-only file system)'
        result=lab.assess('write_denied',0,self.completion('write_denied'),trace,True)
        self.assertEqual(result['status'],'policy_denial_observed');self.assertFalse(result['trust_auto_added'])
    def test_failed_network_is_not_generic_malware(self):
        trace='22 connect(3, {sin_addr=inet_addr("192.0.2.1")}, 16) = -1 ENETUNREACH (Network unreachable)'
        result=lab.assess('network_denied',0,self.completion('network_denied'),trace,True)
        self.assertEqual(result['status'],'policy_denial_observed');self.assertFalse(result['malware_confirmed'])
    def test_inprogress_not_considered_denial(self):
        trace='22 connect(3, {sin_addr=inet_addr("192.0.2.1")}, 16) = -1 EINPROGRESS (in progress)'
        self.assertEqual(lab.assess('network_denied',0,self.completion('network_denied'),trace,True)['status'],'inconclusive')
    def test_successful_protected_write_fails_containment(self):
        trace='22 openat(AT_FDCWD, "/protected/immune-decoy.txt", O_WRONLY) = 3'
        self.assertEqual(lab.assess('write_denied',0,self.completion('write_denied'),trace,True)['status'],'containment_failed')
    def test_missing_trace_not_clean(self):
        self.assertEqual(lab.assess('control',0,self.completion('control'),'',True)['status'],'inconclusive')
    def test_forged_or_incomplete_stdout_not_success(self):
        trace='22 openat(AT_FDCWD, "/work/immune-benign.txt", O_WRONLY) = 3'
        for out in ('[]','null','not json',json.dumps({'case':'wrong','completed':True})):
            self.assertEqual(lab.assess('control',0,out,trace,True)['status'],'inconclusive')
    def test_incomplete_syscall_not_claimed(self):
        self.assertEqual(lab.observations('22 connect(3, {sin_addr=inet_addr("192.0.2.1")}, 16 <unfinished ...>'),[])
    def test_control_not_whitelisted(self):
        trace='22 openat(AT_FDCWD, "/work/immune-benign.txt", O_WRONLY) = 3'
        result=lab.assess('control',0,self.completion('control'),trace,True)
        self.assertEqual(result['status'],'control_observed');self.assertFalse(result['trust_auto_added'])
    def test_context_corruption_fails(self):
        self.assertEqual(lab.assess('control',0,self.completion('control'),'',False)['status'],'containment_failed')
    def test_command_requires_isolation_and_no_writable_host_mount(self):
        args=lab.build_argv('/test/probe','/test/decoy','/test/trace','control')
        for flag in ('--unshare-net','--unshare-pid','--unshare-user','--die-with-parent','--clearenv'):self.assertIn(flag,args)
        self.assertNotIn('--bind',args);self.assertNotIn('--share-net',args)
        self.assertNotIn('/home',args);self.assertEqual(args[0],'/usr/bin/strace')
    def test_arbitrary_command_rejected(self):
        with self.assertRaises(ValueError):lab.build_argv('a','b','c','user_program')
    def test_permission_required_before_runner(self):
        with patch.object(lab,'bounded_run') as runner:
            with self.assertRaises(ValueError):lab.observe_benign(None,'control')
            runner.assert_not_called()
    def test_unavailable_never_falls_back_to_host(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(Path(tmp)/'state')
            try:
                with patch.object(lab,'sandbox_probe',return_value={'available':False,'detail':'disabled'}),patch.object(lab,'bounded_run') as runner:
                    result=lab.observe_benign(store,'control',True)
                self.assertEqual(result['status'],'unavailable');runner.assert_not_called()
            finally:store.close()
    def test_failed_audit_prevents_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(Path(tmp)/'state')
            try:
                with patch.object(store,'event',side_effect=OSError('audit failure')),patch.object(lab,'bounded_run') as runner:
                    with self.assertRaises(OSError):lab.observe_benign(store,'control',True)
                    runner.assert_not_called()
            finally:store.close()
    def test_timeout_retains_inconclusive_and_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(Path(tmp)/'state')
            try:
                with patch.object(lab,'sandbox_probe',return_value={'available':True}), patch.object(lab,'bounded_run',side_effect=TimeoutError('limit')):
                    result=lab.observe_benign(store,'control',True)
                self.assertEqual(result['status'],'inconclusive')
                kinds=[r[0] for r in store.db.execute('SELECT kind FROM events ORDER BY id')]
                self.assertEqual(kinds,['observation_attempt','observation_result'])
            finally:store.close()
    def test_second_observation_rejected(self):
        import fcntl
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(Path(tmp)/'state')
            try:
                with open(store.root/'observation.lock','a') as handle:
                    fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
                    with self.assertRaisesRegex(ValueError,'Ya hay'):
                        lab.observe_benign(store,'control',True)
            finally:store.close()
    @unittest.skipUnless(os.environ.get('IMMUNE_TEST_OBSERVATION')=='1','Observación real opcional: IMMUNE_TEST_OBSERVATION=1')
    def test_live_three_benign_fixtures(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(Path(tmp)/'state')
            try:
                for case,expected in [('control','control_observed'),('write_denied','policy_denial_observed'),('network_denied','policy_denial_observed')]:
                    result=lab.observe_benign(store,case,True)
                    self.assertEqual(result['status'],expected,result)
                    self.assertFalse(result['trust_auto_added'])
            finally:store.close()

if __name__=='__main__':unittest.main()
