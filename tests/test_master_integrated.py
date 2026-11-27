"""Supervisión y clasificación; dobles no son validación real de motores."""
import json,subprocess,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from immune_local import integrated_lab as lab
class IntegratedTests(unittest.TestCase):
    def test_all_pass(self):self.assertEqual(lab.classify({k:{'status':'passed'} for k in ('static','clamav','sandbox','slm')}),'completed_requested_fixtures')
    def test_absent_partial(self):self.assertEqual(lab.classify({'static':{'status':'passed'},'slm':{'status':'unavailable'}}),'partial')
    def test_not_requested_partial(self):self.assertEqual(lab.classify({'static':{'status':'passed'},'slm':{'status':'not_requested'}}),'partial')
    def test_failure_not_hidden(self):self.assertEqual(lab.classify({'static':{'status':'passed'},'slm':{'status':'failed'}}),'failed')
    def test_timeout_failed(self):self.assertEqual(lab.classify({'x':{'status':'timeout'}}),'failed')
    def test_interrupted_failed(self):self.assertEqual(lab.classify({'x':{'status':'interrupted'}}),'failed')
    def test_unknown_partial(self):self.assertEqual(lab.classify({'x':{'status':'strange'}}),'partial')
    def test_wrong_set_not_passed(self):self.assertEqual(lab.classify({k:{'status':'passed'} for k in ('a','b','c','d')}),'partial')
    def test_zero_duration(self):
        with self.assertRaises(ValueError):lab.validate_duration(0)
    def test_large_duration(self):
        with self.assertRaises(ValueError):lab.validate_duration(301)
    def test_bool_duration(self):
        with self.assertRaises(ValueError):lab.validate_duration(True)
    def test_valid_duration(self):self.assertEqual(lab.validate_duration(60),60)
    def test_no_config_no_inference(self):
        with tempfile.TemporaryDirectory() as d:self.assertEqual(lab.component('slm',Path(d),1)['status'],'unavailable')
    def test_unknown_component(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):lab.component('other',Path(d),1)
    def test_clamav_unavailable(self):
        with tempfile.TemporaryDirectory() as d,patch('immune_local.clamav_validation.run_validation',return_value=({'status':'unavailable'},Path(d))):
            self.assertEqual(lab.component('clamav',Path(d),1)['status'],'unavailable')
    def test_clamav_failure(self):
        with tempfile.TemporaryDirectory() as d,patch('immune_local.clamav_validation.run_validation',return_value=({'status':'failed'},Path(d))):
            self.assertEqual(lab.component('clamav',Path(d),1)['status'],'failed')
    def test_metric_no_process_not_zero(self):self.assertIsNone(lab.sample_owned([], {})['rss_sum_mib'])
    def test_inaccessible_children_still_measure_worker(self):
        class Process:pid=123
        with patch.object(lab,'descendants',side_effect=PermissionError),patch.object(lab,'process_sample',return_value={'start_ticks':1,'cpu_seconds':2,'rss_mib':3}):
            r=lab.sample_owned([Process()],{});self.assertEqual(r['rss_sum_mib'],3);self.assertEqual(r['descendant_enumeration_errors'],1)
    def test_no_cpu_reading_is_null(self):self.assertIsNone(lab.sample_owned([], {})['cpu_seconds_observed_lower_bound'])
    def test_static_real(self):
        with tempfile.TemporaryDirectory() as d:
            r=lab.static_work(Path(d),1);self.assertEqual(r['status'],'passed');self.assertTrue(r['source_unchanged']);self.assertGreater(r['chunks'],0);self.assertGreater(r['cache_hits'],0);self.assertFalse(r['samples_executed']);self.assertTrue(r['recency_saved_at_close'])
    def test_cli_light_real(self):
        root=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as d:
            p=subprocess.run([sys.executable,str(root/'lab_integrated.py'),'--light','--duration','1','--reports',d],capture_output=True,timeout=20)
            self.assertEqual(p.returncode,2,p.stdout+p.stderr)
            r=json.loads(next(Path(d).glob('*/report.json')).read_text());self.assertEqual(r['status'],'partial');self.assertEqual(r['components']['static']['status'],'passed');self.assertFalse(r['full_stack_validated']);self.assertFalse(r['benign_copies_may_have_executed'])
    def test_plan_does_not_create_reports(self):
        root=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'absent';p=subprocess.run([sys.executable,str(root/'lab_integrated.py'),'--reports',str(out)],capture_output=True,timeout=10)
            self.assertEqual(p.returncode,0);self.assertFalse(out.exists())
    def test_conflicting_options(self):
        root=Path(__file__).resolve().parents[1]
        p=subprocess.run([sys.executable,str(root/'lab_integrated.py'),'--run','--light'],capture_output=True,timeout=10);self.assertEqual(p.returncode,1)
if __name__=='__main__':unittest.main()
