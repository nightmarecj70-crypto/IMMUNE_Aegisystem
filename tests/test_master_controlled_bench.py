"""Contabilidad del banco con casos ficticios y dobles; no ejecución de malware."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from immune_local.controlled_bench import evaluate_social,validate_dataset,load_dataset,summarize_boundaries,antivirus_metrics,combined_status
from immune_local.clamav import ScanResult
from immune_local.clamav_validation import EICAR
from lab_controlled_bench import DATASET,run_bench,render
from lab_ambiguity_review import run_demo as sandbox_demo,FIXTURES
from lab_av_retention import run_demo as av_demo

class Scanner:
    def scan(self,data):
        return ScanResult('matched' if data==EICAR else 'no_match',hashlib.sha256(data).hexdigest(),
                          'Eicar-Test-Signature' if data==EICAR else '',version='ClamAV test')


def observer(p,sha,authorized,timeout):
    text=p.read_text();events=[]
    if '/protected' in text:events=[{'operation':'write_open_attempt','target_role':'protected_decoy','syscall':'openat','return_value':-1,'errno':'EROFS','attribution':'authorized_interpreter_after_filter_load'}]
    if 'connect_ex' in text:events=[{'operation':'network_connect_attempt','target_role':'documentation_ipv4','syscall':'connect','return_value':-1,'errno':'ENETUNREACH','attribution':'authorized_interpreter_after_filter_load'}]
    return {'sample_sha256':sha,'status':'completed_unclassified','observation_completed':True,
            'launcher_policy_verified':True,'snapshot_unchanged':True,'decoy_unchanged':True,'original_executed':False,
            'limits':{'timeout_seconds':5,'new_network_namespace_requested':True},
            'trace':{'status':'observed','filtered_interpreter_count':1,'pending_calls':0,'selected_calls_only':True,'events':events}}


class SocialTests(unittest.TestCase):
    def setUp(self):self.dataset,_=load_dataset(DATASET)
    def test_known_counts_preserve_errors(self):
        r=evaluate_social(self.dataset)
        self.assertEqual(r['counts'],{'tp':3,'fp':1,'tn':3,'fn':1})
        self.assertEqual(r['omissions'],['P04']);self.assertEqual(r['false_alarms'],['C03'])
    def test_accounting_sum(self):
        r=evaluate_social(self.dataset);self.assertEqual(sum(r['counts'].values()),r['cases'])
    def test_no_html_or_network_execution(self):
        r=evaluate_social(self.dataset);self.assertFalse(r['html_executed']);self.assertFalse(r['network_requested'])
        self.assertFalse(r['actual_browser_interception_measured'])
    def test_no_source_html_in_details(self):self.assertNotIn('html',evaluate_social(self.dataset)['details'][0])
    def test_duplicate_ids_rejected(self):
        self.dataset['cases'][1]['id']='P01'
        with self.assertRaises(ValueError):validate_dataset(self.dataset)
    def test_invalid_labels_rejected(self):
        self.dataset['cases'][0]['label']='malware'
        with self.assertRaises(ValueError):validate_dataset(self.dataset)
    def test_non_fictitious_origin_rejected(self):
        self.dataset['cases'][0]['url']='https://www.pinterest.com/'
        with self.assertRaises(ValueError):validate_dataset(self.dataset)
    def test_empty_dataset_rejected(self):
        self.dataset['cases']=[]
        with self.assertRaises(ValueError):validate_dataset(self.dataset)
    def test_oversized_html_rejected(self):
        self.dataset['cases'][0]['html']='x'*16385
        with self.assertRaises(ValueError):validate_dataset(self.dataset)
    def test_non_string_fields_rejected(self):
        self.dataset['cases'][0]['reason']=False
        with self.assertRaises(ValueError):validate_dataset(self.dataset)
    def test_unknown_source_rejected(self):
        self.dataset['label_source']='independent'
        with self.assertRaises(ValueError):validate_dataset(self.dataset)


class BenchTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        s=self.root/'sandbox';s.mkdir();self.sandbox=sandbox_demo(s,True,scanner=Scanner(),observer=observer)
        a=self.root/'antivirus';a.mkdir();self.av=av_demo(a,Scanner())
        # Solo para comprobar validador de forma/consistencia; los informes
        # entregados por los dobles siguen marcados como dobles en producción.
        self.av_real_shape=copy.deepcopy(self.av);self.av_real_shape['measurement']='real_clamav'
        self.social=evaluate_social(load_dataset(DATASET)[0])
    def tearDown(self):self.temp.cleanup()
    def test_boundary_case_denial_own_fixtures(self):
        r=summarize_boundaries(self.sandbox,FIXTURES)
        self.assertTrue(r['complete']);self.assertEqual(r['denied_boundary_cases'],2)
        self.assertEqual(r['denial_ratio_own_fixtures'],{'numerator':2,'denominator':2})
        self.assertIsNone(r['general_malware_block_rate'])
    def test_missing_case_unscored(self):
        self.sandbox['cases'].pop()
        r=summarize_boundaries(self.sandbox,FIXTURES)
        self.assertFalse(r['complete']);self.assertEqual(r['unscored_boundary_cases'],2)
        self.assertIsNone(r['denial_ratio_own_fixtures'])
    def test_duplicate_case_invalid(self):
        self.sandbox['cases'][1]=self.sandbox['cases'][2]
        self.assertFalse(summarize_boundaries(self.sandbox,FIXTURES)['complete'])
    def test_declared_pass_does_not_override_trace(self):
        self.sandbox['cases'][1]['result']['execution']['trace']['status']='inconclusive'
        self.assertFalse(summarize_boundaries(self.sandbox,FIXTURES)['complete'])
    def test_wrong_snapshot_trace_rejected(self):
        self.sandbox['cases'][1]['result']['execution']['sample_sha256']='0'*64
        self.assertFalse(summarize_boundaries(self.sandbox,FIXTURES)['complete'])
    def test_successful_boundary_not_denial(self):
        event=self.sandbox['cases'][2]['result']['execution']['trace']['events'][0]
        event['return_value']=0;event['errno']=None
        r=summarize_boundaries(self.sandbox,FIXTURES);self.assertFalse(r['complete']);self.assertEqual(r['denied_boundary_cases'],1)
    def test_scanner_error_no_denial_ratio(self):
        self.sandbox['cases'][1]['result']['scan']['status']='error'
        self.assertIsNone(summarize_boundaries(self.sandbox,FIXTURES)['denial_ratio_own_fixtures'])
    def test_antivirus_real_shape_validated(self):self.assertTrue(antivirus_metrics(self.av_real_shape)['complete'])
    def test_antivirus_double_not_real(self):self.assertFalse(antivirus_metrics(self.av)['complete'])
    def test_antivirus_declared_pass_not_enough(self):
        self.assertFalse(antivirus_metrics({'status':'passed_fixed_fixtures','measurement':'real_clamav'})['complete'])
    def test_modified_restoration_id_rejected(self):
        self.av_real_shape['cases'][1]['restoration']['id']='0'*32
        self.assertFalse(antivirus_metrics(self.av_real_shape)['complete'])
    def test_changed_scanner_version_rejected(self):
        self.av_real_shape['cases'][1]['result']['scan']['version']='ClamAV other'
        self.assertFalse(antivirus_metrics(self.av_real_shape)['complete'])
    def test_detection_errors_not_green(self):
        boundaries=summarize_boundaries(self.sandbox,FIXTURES)
        self.assertEqual(combined_status(self.social,self.av_real_shape,boundaries),'completed_with_detection_errors')
    def test_incomplete_components_not_validated(self):
        self.assertEqual(combined_status(self.social,self.av_real_shape,{'complete':False}),'not_validated')
    def test_static_only_never_calls_engines(self):
        target=self.root/'static';target.mkdir()
        with patch('lab_controlled_bench.av_demo') as av,patch('lab_controlled_bench.sandbox_demo') as sandbox:
            r=run_bench(target)
            av.assert_not_called();sandbox.assert_not_called()
        self.assertEqual(r['status'],'static_only');self.assertTrue(r['dataset_file_unchanged'])
    def test_orchestration_preserves_errors(self):
        target=self.root/'all';target.mkdir()
        with patch('lab_controlled_bench.av_demo',return_value=self.av_real_shape),patch('lab_controlled_bench.sandbox_demo',return_value=self.sandbox):
            r=run_bench(target,True)
        self.assertEqual(r['status'],'completed_with_detection_errors');self.assertFalse(r['protection_certified'])
    def test_dataset_change_invalidates(self):
        target=self.root/'changed';target.mkdir()
        with patch('lab_controlled_bench.dataset_unchanged',return_value=False):
            r=run_bench(target)
        self.assertEqual(r['status'],'not_validated')
    def test_report_escapes_source(self):
        self.assertNotIn('<script>',render({'stdout':'<script>alert(1)</script>'}))

if __name__=='__main__':unittest.main()
