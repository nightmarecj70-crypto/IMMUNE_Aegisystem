"""Reloj inyectado y snapshots benignos; sin red, ejecución ni aprobaciones automáticas."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from immune_local.snapshot_trust import SnapshotTrust,resource_key,MAX_BYTES
from immune_local.storage import Store
from lab_snapshot_trust import URL,CONTROL,CHANGED,ALERT,run_demo,render


class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)/'state'
        self.store=Store(self.root);self.current=1000.0
        self.memory=SnapshotTrust(self.store,clock=lambda:self.current)
        self.sha=hashlib.sha256(CONTROL).hexdigest()
    def tearDown(self):self.store.close();self.temp.cleanup()
    def approve(self,url=URL,data=CONTROL,ttl=60):
        return self.memory.approve(url,data,hashlib.sha256(data).hexdigest(),acknowledged=True,ttl=ttl)
    def test_unapproved_not_suppressed(self):
        r=self.memory.review(URL,CONTROL);self.assertEqual(r['trust_status'],'not_approved');self.assertFalse(r['repeat_prompt_suppressed'])
    def test_explicit_approval_matches(self):
        self.approve();r=self.memory.review(URL,CONTROL)
        self.assertEqual(r['trust_status'],'approval_match');self.assertTrue(r['repeat_prompt_suppressed']);self.assertIsNone(r['safe'])
    def test_persistence_after_reopen(self):
        self.approve();self.store.close();self.store=Store(self.root)
        self.memory=SnapshotTrust(self.store,clock=lambda:self.current)
        self.assertEqual(self.memory.review(URL,CONTROL)['trust_status'],'approval_match')
    def test_exact_expiry(self):
        self.approve();self.current+=60
        self.assertEqual(self.memory.review(URL,CONTROL)['trust_status'],'expired')
    def test_clock_before_approval(self):
        self.approve();self.current-=1
        self.assertEqual(self.memory.review(URL,CONTROL)['trust_status'],'clock_before_approval')
    def test_invalid_clock(self):
        for value in (float('nan'),float('inf'),True,-1,'1000'):
            self.current=value
            with self.assertRaises(ValueError):self.memory.review(URL,CONTROL)
    def test_change_requires_review(self):
        self.approve();r=self.memory.review(URL,CHANGED)
        self.assertEqual(r['trust_status'],'content_changed');self.assertEqual(r['decision'],'review');self.assertFalse(r['repeat_prompt_suppressed'])
    def test_alert_not_suppressed(self):
        self.approve();r=self.memory.review(URL,ALERT)
        self.assertEqual(r['trust_status'],'signals_detected');self.assertIn('password_request',r['signal_codes'])
    def test_signaled_snapshot_cannot_be_approved(self):
        with self.assertRaises(ValueError):self.approve(data=ALERT)
        self.assertEqual(self.memory.stats()['rows'],0)
    def test_new_hash_signal_same_content(self):
        self.approve();self.store.signature(self.sha,'benign test signal')
        r=self.memory.review(URL,CONTROL)
        self.assertEqual(r['trust_status'],'signals_detected');self.assertFalse(r['repeat_prompt_suppressed'])
    def test_local_hash_signal_rejects_approval(self):
        self.store.signature(self.sha,'benign test signal')
        with self.assertRaises(ValueError):self.approve()
    def test_filters_run_on_each_hit(self):
        self.approve()
        from immune_local.snapshot_trust import inspect
        with patch('immune_local.snapshot_trust.inspect',wraps=inspect) as fn:
            self.memory.review(URL,CONTROL);self.memory.review(URL,CONTROL)
        self.assertEqual(fn.call_count,2)
    def test_policy_change_invalidates(self):
        self.approve()
        with patch('immune_local.snapshot_trust.policy_key',return_value='0'*64):
            r=self.memory.review(URL,CONTROL)
        self.assertEqual(r['trust_status'],'policy_changed');self.assertFalse(r['repeat_prompt_suppressed'])
    def test_other_path_not_approved(self):
        self.approve();self.assertEqual(self.memory.review(URL+'/other',CONTROL)['trust_status'],'not_approved')
    def test_other_query_not_approved(self):
        self.approve();self.assertEqual(self.memory.review(URL+'?version=2',CONTROL)['trust_status'],'not_approved')
    def test_other_origin_not_approved(self):
        self.approve();self.assertEqual(self.memory.review(URL.replace('study.','other.'),CONTROL)['trust_status'],'not_approved')
    def test_subdomain_not_approved(self):
        self.approve();self.assertEqual(self.memory.review(URL.replace('study.','sub.study.'),CONTROL)['trust_status'],'not_approved')
    def test_other_port_not_approved(self):
        self.approve();self.assertEqual(self.memory.review(URL.replace('.invalid/','.invalid:8443/'),CONTROL)['trust_status'],'not_approved')
    def test_fragment_same_resource(self):
        self.approve();self.assertEqual(self.memory.review(URL+'#chapter',CONTROL)['trust_status'],'approval_match')
    def test_https_default_port_equivalent(self):
        self.approve();self.assertEqual(self.memory.review(URL.replace('.invalid/','.invalid:443/'),CONTROL)['trust_status'],'approval_match')
    def test_revoke(self):
        self.approve();self.assertEqual(self.memory.revoke(URL)['status'],'revoked')
        self.assertEqual(self.memory.review(URL,CONTROL)['trust_status'],'not_approved')
    def test_revoke_missing(self):self.assertEqual(self.memory.revoke(URL)['status'],'not_present')
    def test_acknowledgment_required(self):
        for value in (False,1,'yes'):
            with self.assertRaises(ValueError):self.memory.approve(URL,CONTROL,self.sha,acknowledged=value)
    def test_expected_hash_required(self):
        for sha in ('0'*64,'',None):
            with self.assertRaises(ValueError):self.memory.approve(URL,CONTROL,sha,acknowledged=True)
    def test_invalid_ttl(self):
        for ttl in (0,86401,True,float('nan'),float('inf'),'60'):
            with self.assertRaises(ValueError):self.approve(ttl=ttl)
    def test_https_only_no_userinfo(self):
        for url in ('http://example.invalid/','https://user:pass@example.invalid/','file:///tmp/sample','https://example.invalid:0/'):
            with self.assertRaises(ValueError):self.approve(url=url)
    def test_url_controls_and_size(self):
        for url in ('https://exam ple.invalid/','https://example.invalid/\n','https://example.invalid/'+'x'*512):
            with self.assertRaises(ValueError):resource_key(url)
    def test_data_limit_utf8_type(self):
        for data in ('text',b'x'*(MAX_BYTES+1),b'\xff'):
            with self.assertRaises((ValueError,UnicodeError)):self.memory.review(URL,data)
    def test_metadata_no_html_or_query_token(self):
        url=URL+'?token=secret-fictitious'
        self.approve(url=url)
        row=dict(self.store.db.execute('SELECT * FROM snapshot_trust18').fetchone())
        self.assertNotIn('secret-fictitious',str(row));self.assertNotIn('Horario',str(row))
    def test_lookup_does_not_write(self):
        self.approve();changes=self.store.db.total_changes
        self.memory.review(URL,CONTROL);self.memory.review(URL,CONTROL)
        self.assertEqual(self.store.db.total_changes,changes)
    def test_legacy_domain_trust_not_adopted(self):
        self.store.trust(URL,1,'')
        self.assertEqual(self.memory.review(URL,CONTROL)['trust_status'],'not_approved')
    def test_no_automatic_rules_or_safety(self):
        self.approve();r=self.memory.review(URL,CONTROL)
        for key in ('trust_auto_added','active_rules_changed','site_authenticated','continuous_monitoring','zero_day_confirmed','samples_executed'):
            self.assertFalse(r[key])
        self.assertIsNone(r['safe'])
    def test_expired_entries_pruned_on_approval(self):
        self.approve();self.current+=61;self.approve(url=URL+'/next')
        self.assertEqual(self.memory.stats()['rows'],1)
    def test_capacity_refuses_growth(self):
        with patch('immune_local.snapshot_trust.MAX_ROWS',1):
            self.approve()
            with self.assertRaises(ValueError):self.approve(url=URL+'/next')
            self.approve();self.assertEqual(self.memory.stats()['rows'],1)
    def test_malformed_record_not_suppressed(self):
        self.approve();self.store.db.execute("UPDATE snapshot_trust18 SET expires='invalid'");self.store.db.commit()
        r=self.memory.review(URL,CONTROL)
        self.assertEqual(r['trust_status'],'record_invalid');self.assertFalse(r['repeat_prompt_suppressed'])
    def test_no_builtin_pinterest_approval(self):
        self.assertEqual(self.memory.review('https://www.pinterest.com/',CONTROL)['trust_status'],'not_approved')
    def test_report_escapes_content(self):
        r=render({'data':'<script>alert(1)</script>'})
        self.assertNotIn('<script>',r);self.assertIn('default-src',r)
    def test_demo_plan_no_approval(self):
        r=run_demo(Path(self.temp.name),False)
        self.assertEqual(r['status'],'plan_only');self.assertNotIn('approval',r['steps'])

if __name__=='__main__':unittest.main()
