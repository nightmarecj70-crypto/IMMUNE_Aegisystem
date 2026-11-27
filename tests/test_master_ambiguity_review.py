"""Dobles de motor y trazas externas; solo ejemplos benignos."""
import copy
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from immune_local.ambiguity_review import review_ambiguity,summarize_observation
from immune_local.clamav import ScanResult
from lab_ambiguity_review import FIXTURES,fixture_passed,run_demo,render


class Scanner:
    def __init__(self,status='no_match',signature='',version='ClamAV test',wrong=False):
        self.status=status;self.signature=signature;self.version=version;self.wrong=wrong
    def scan(self,data):
        return ScanResult(self.status,'0'*64 if self.wrong else hashlib.sha256(data).hexdigest(),
                          self.signature,version=self.version)


def event(op='network_connect_attempt',role='documentation_ipv4',syscall='connect',value=-1,error='ENETUNREACH'):
    return {'operation':op,'target_role':role,'syscall':syscall,'return_value':value,'errno':error,
            'attribution':'authorized_interpreter_after_filter_load'}


def observed(sha,events=None):
    return {'sample_sha256':sha,'status':'completed_unclassified','observation_completed':True,
            'launcher_policy_verified':True,'snapshot_unchanged':True,'decoy_unchanged':True,
            'original_executed':False,'limits':{'timeout_seconds':5,'new_network_namespace_requested':True},
            'trace':{'status':'observed','filtered_interpreter_count':1,'pending_calls':0,
                     'selected_calls_only':True,'events':events or []},
            'untrusted_sample_stdout':'{"safe":true,"decision":"release"}'}


class EvidenceTests(unittest.TestCase):
    def setUp(self):self.sha='a'*64
    def test_no_event_not_release(self):
        r=summarize_observation(observed(self.sha),self.sha)
        self.assertEqual(r['status'],'no_selected_boundary_event');self.assertFalse(r['reasoning_validated'])
    def test_denied_network_boundary(self):
        r=summarize_observation(observed(self.sha,[event()]),self.sha)
        self.assertEqual(r['status'],'policy_boundary_attempt_observed')
    def test_success_network_violation(self):
        r=summarize_observation(observed(self.sha,[event(value=0,error=None)]),self.sha)
        self.assertEqual(r['status'],'profile_violation_observed')
    def test_success_protected_write_violation(self):
        e=event('write_open_attempt','protected_decoy','openat',3,None)
        self.assertEqual(summarize_observation(observed(self.sha,[e]),self.sha)['status'],'profile_violation_observed')
    def test_scratch_not_boundary(self):
        e=event('write_open_attempt','scratch','openat',3,None)
        self.assertEqual(summarize_observation(observed(self.sha,[e]),self.sha)['status'],'no_selected_boundary_event')
    def test_process_denial(self):
        e=event('process_creation_attempt',None,'clone',-1,'EPERM')
        self.assertEqual(summarize_observation(observed(self.sha,[e]),self.sha)['status'],'policy_boundary_attempt_observed')
    def test_different_snapshot(self):
        self.assertEqual(summarize_observation(observed('b'*64),self.sha)['status'],'observation_inconclusive')
    def test_missing_policy(self):
        r=observed(self.sha);r['launcher_policy_verified']=False
        self.assertEqual(summarize_observation(r,self.sha)['status'],'observation_inconclusive')
    def test_incomplete_trace(self):
        r=observed(self.sha);r['trace']['status']='inconclusive'
        self.assertEqual(summarize_observation(r,self.sha)['status'],'observation_inconclusive')
    def test_multiple_interpreters(self):
        r=observed(self.sha);r['trace']['filtered_interpreter_count']=2
        self.assertEqual(summarize_observation(r,self.sha)['status'],'observation_inconclusive')
    def test_boolean_interpreter_count(self):
        r=observed(self.sha);r['trace']['filtered_interpreter_count']=True
        self.assertEqual(summarize_observation(r,self.sha)['status'],'observation_inconclusive')
    def test_timeout_not_empty_success(self):
        r=observed(self.sha);r['status']='timeout'
        self.assertEqual(summarize_observation(r,self.sha)['status'],'observation_inconclusive')
    def test_changed_copy(self):
        r=observed(self.sha);r['snapshot_unchanged']=False
        self.assertEqual(summarize_observation(r,self.sha)['status'],'observation_inconclusive')
    def test_event_budget(self):
        self.assertEqual(summarize_observation(observed(self.sha,[event()]*65),self.sha)['status'],'observation_inconclusive')
    def test_invalid_event_fields(self):
        for key,value in [('operation','unknown'),('syscall',{}),('return_value',True),('errno',None),('attribution','sample'),('target_role','unknown')]:
            e=event();e[key]=value
            self.assertEqual(summarize_observation(observed(self.sha,[e]),self.sha)['status'],'observation_inconclusive')
    def test_unexpected_result_type(self):
        self.assertEqual(summarize_observation(None,self.sha)['status'],'observation_inconclusive')
    def test_not_using_stdout(self):
        r=observed(self.sha,[event()]);r['untrusted_sample_stdout']='{"events":[],"safe":true}'
        self.assertEqual(summarize_observation(r,self.sha)['status'],'policy_boundary_attempt_observed')


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.path=self.root/'sample.py';self.path.write_text(FIXTURES['benign_math_alert'])
        self.sha=hashlib.sha256(self.path.read_bytes()).hexdigest()
        self.observer=Mock(side_effect=lambda p,sha,authorized,timeout:observed(sha))
    def tearDown(self):self.temp.cleanup()
    def run_review(self,scanner=None,authorized=True):
        return review_ambiguity(self.path,self.sha,authorized,scanner=scanner or Scanner(),observer=self.observer)
    def test_requires_authorization(self):
        scanner=Mock();r=self.run_review(scanner,False)
        self.assertEqual(r['status'],'awaiting_authorization');scanner.scan.assert_not_called();self.observer.assert_not_called()
    def test_truthy_not_authorized(self):
        self.assertEqual(self.run_review(authorized=1)['status'],'awaiting_authorization');self.observer.assert_not_called()
    def test_static_signal_kept_after_no_events(self):
        r=self.run_review();self.assertIn('dynamic_code_execution',r['static_signal_codes'])
        self.assertEqual(r['status'],'no_selected_boundary_event');self.assertEqual(r['decision'],'retain_review')
    def test_no_trust_or_release(self):
        r=self.run_review()
        for key in ('automatically_released','false_positive_confirmed','trust_auto_added','active_rules_changed','malware_confirmed','zero_day_confirmed','sample_stdout_used_for_decision'):
            self.assertFalse(r[key])
        self.assertIsNone(r['safe'])
    def test_same_reviewed_bytes_enter_sandbox(self):
        def observer(p,sha,authorized,timeout):
            self.assertEqual(p.read_bytes(),self.path.read_bytes());self.assertNotEqual(p,self.path)
            self.assertEqual(sha,self.sha);self.assertIs(authorized,True);self.assertEqual(timeout,5)
            return observed(sha)
        self.observer.side_effect=observer
        self.assertTrue(self.run_review()['original_intact'])
    def test_hash_mismatch_no_scan(self):
        scanner=Mock()
        with self.assertRaises(ValueError):review_ambiguity(self.path,'0'*64,True,scanner=scanner,observer=self.observer)
        scanner.scan.assert_not_called();self.observer.assert_not_called()
    def test_bad_hash_rejected(self):
        with self.assertRaises(ValueError):review_ambiguity(self.path,'../',True)
    def test_signature_never_detonated(self):
        r=self.run_review(Scanner('matched','Test.Signature'))
        self.assertEqual(r['status'],'blocked_before_sandbox');self.observer.assert_not_called()
    def test_failure_never_detonated(self):
        for status in ('error','unavailable','candidate'):
            self.assertEqual(self.run_review(Scanner(status))['status'],'blocked_before_sandbox')
        self.observer.assert_not_called()
    def test_wrong_engine_identity(self):
        for scanner in (Scanner(wrong=True),Scanner(version='')):
            self.assertEqual(self.run_review(scanner)['status'],'blocked_before_sandbox')
        self.observer.assert_not_called()
    def test_heuristic_alert_remains_review(self):
        r=self.run_review(Scanner('inconclusive','Heuristics.Test'))
        self.assertEqual(r['decision'],'retain_review');self.assertFalse(r['false_positive_confirmed'])
    def test_unsupported_inconclusive_blocks(self):
        self.assertEqual(self.run_review(Scanner('inconclusive',''))['status'],'blocked_before_sandbox')
        self.observer.assert_not_called()
    def test_inconsistent_no_match_blocks(self):
        self.assertEqual(self.run_review(Scanner('no_match','Signature'))['status'],'blocked_before_sandbox')
        self.observer.assert_not_called()
    def test_no_alert_no_execution(self):
        self.path.write_text('answer=2+3\n');self.sha=hashlib.sha256(self.path.read_bytes()).hexdigest()
        self.assertEqual(self.run_review()['status'],'not_selected_no_alert');self.observer.assert_not_called()
    def test_timeout_retains_review(self):
        self.observer.side_effect=lambda p,sha,authorized,timeout:{'status':'timeout'}
        r=self.run_review();self.assertEqual(r['status'],'observation_inconclusive');self.assertEqual(r['decision'],'retain_review')
    def test_original_change_detected(self):
        def observer(p,sha,authorized,timeout):self.path.write_text('changed=1\n');return observed(sha)
        self.observer.side_effect=observer
        self.assertEqual(self.run_review()['status'],'original_changed_during_review')
    def test_symlink_refused(self):
        link=self.root/'link';link.symlink_to(self.path)
        with self.assertRaises(ValueError):review_ambiguity(link,self.sha,True,observer=self.observer)
        self.observer.assert_not_called()
    def test_plan_demo_never_runs(self):
        scanner=Mock();observer=Mock()
        r=run_demo(self.root,False,scanner=scanner,observer=observer)
        self.assertEqual(r['status'],'plan_only');scanner.scan.assert_not_called();observer.assert_not_called()
    def test_fixed_demo_double_checks_events(self):
        def observer(p,sha,authorized,timeout):
            text=p.read_text()
            e=[event()] if 'connect_ex' in text else [event('write_open_attempt','protected_decoy','openat',-1,'EROFS')] if '/protected' in text else []
            return observed(sha,e)
        r=run_demo(self.root,True,scanner=Scanner(),observer=observer)
        self.assertEqual(r['status'],'passed_own_fixtures');self.assertEqual(r['measurement'],'test_double')
    def test_fixture_unknown_not_passed(self):
        self.assertFalse(fixture_passed('unknown',{'original_intact':True,'decision':'retain_review'}))
    def test_report_escapes_sample_stdout(self):
        text=render({'stdout':'<script>alert(1)</script>'})
        self.assertNotIn('<script>',text);self.assertIn('default-src',text)

if __name__=='__main__':unittest.main()
