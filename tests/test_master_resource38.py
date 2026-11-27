"""Política con relojes/métricas simuladas y auxiliares fijos reales pequeños."""
import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from immune_local.resource_policy38 import Budget, AdmissionGate
from immune_local import resource_lab38 as lab
import lab_resources38 as cli
METRICS={'available_mib':1024,'cpu_percent_one_core':10,'temperature_celsius':50}
class PolicyTests(unittest.TestCase):
 def test_admit_and_release(self):
  g=AdmissionGate();decision=g.acquire(METRICS,0);self.assertEqual(decision['action'],'admit');self.assertEqual(g.release(decision['token'],20)['action'],'released')
 def test_one_active_job(self):
  g=AdmissionGate();g.acquire(METRICS,0);self.assertEqual(g.acquire(METRICS,10)['reason'],'one_active_job')
 def test_token_reuse_refused(self):
  g=AdmissionGate();d=g.acquire(METRICS,0);g.release(d['token'])
  with self.assertRaises(ValueError):g.release(d['token'])
 def test_launch_rate(self):
  g=AdmissionGate();d=g.acquire(METRICS,0);g.release(d['token']);self.assertEqual(g.acquire(METRICS,1)['reason'],'launch_rate');self.assertEqual(g.acquire(METRICS,2)['action'],'admit')
 def test_memory_pressure_cooldown(self):
  g=AdmissionGate();self.assertEqual(g.acquire(dict(METRICS,available_mib=100),0)['reason'],'memory_pressure');self.assertEqual(g.acquire(METRICS,1)['reason'],'cooldown');self.assertEqual(g.acquire(METRICS,5)['action'],'admit')
 def test_unknown_memory_not_zero_or_pass(self):
  self.assertEqual(AdmissionGate().acquire(dict(METRICS,available_mib=None),0)['reason'],'memory_unavailable')
 def test_cpu_pause(self):
  self.assertEqual(AdmissionGate().acquire(dict(METRICS,cpu_percent_one_core=80),0)['reason'],'owned_cpu_pressure')
 def test_thermal_hysteresis(self):
  g=AdmissionGate();self.assertEqual(g.acquire(dict(METRICS,temperature_celsius=76),0)['reason'],'temperature_pause')
  self.assertEqual(g.acquire(dict(METRICS,temperature_celsius=70),6)['reason'],'temperature_recovery_not_observed')
  self.assertEqual(g.acquire(dict(METRICS,temperature_celsius=64),7)['action'],'admit')
 def test_hot_then_missing_sensor_not_resumed(self):
  g=AdmissionGate();g.acquire(dict(METRICS,temperature_celsius=76),0);self.assertEqual(g.acquire(dict(METRICS,temperature_celsius=None),6)['reason'],'temperature_recovery_not_observed')
 def test_thermal_stop_latched(self):
  g=AdmissionGate();self.assertEqual(g.acquire(dict(METRICS,temperature_celsius=85),0)['action'],'stop');self.assertEqual(g.acquire(METRICS,20)['reason'],'latched_stop')
 def test_unknown_thermal_light_only(self):
  row=dict(METRICS,temperature_celsius=None)
  self.assertEqual(AdmissionGate().acquire(row,0,'light')['action'],'admit');self.assertEqual(AdmissionGate().acquire(row,0,'deep')['reason'],'deep_measurements_unavailable')
 def test_unknown_cpu_deep_blocked(self):self.assertEqual(AdmissionGate().acquire(dict(METRICS,cpu_percent_one_core=None),0,'deep')['reason'],'deep_measurements_unavailable')
 def test_invalid_numbers(self):
  for value in (float('nan'),float('inf'),True,-1):
   with self.subTest(value=value):self.assertEqual(AdmissionGate().acquire(dict(METRICS,available_mib=value),0)['action'],'defer')
 def test_bad_clock(self):
  g=AdmissionGate();g.acquire(dict(METRICS,available_mib=0),10)
  with self.assertRaises(ValueError):g.acquire(METRICS,9)
 def test_worker_rss_stop(self):
  g=AdmissionGate();d=g.acquire(METRICS,0);self.assertEqual(g.release(d['token'],100)['action'],'stop');self.assertEqual(g.acquire(METRICS,20)['action'],'stop')
 def test_invalid_budget(self):
  with self.assertRaises(ValueError):Budget(resume_celsius=80)
  with self.assertRaises(ValueError):Budget(worker_virtual_mib=1024)
 def test_fake_token_cannot_release(self):
  g=AdmissionGate();g.acquire(METRICS,0)
  with self.assertRaises(ValueError):g.release(999)
class MeasurementTests(unittest.TestCase):
 def test_missing_sensor_is_not_thermal_validation(self):self.assertEqual(lab.final_status(10,1,[],[],[],False,0),'short_scope_completed_temperature_unavailable')
 def test_known_sensor_scope_only(self):self.assertEqual(lab.final_status(10,1,[],[],[],True,0),'short_scope_completed_sensor_scope_only')
 def test_stop_and_gap_do_not_pass(self):
  self.assertEqual(lab.final_status(10,1,[],[{}],[],True,0),'failed_or_interrupted');self.assertEqual(lab.final_status(10,1,[],[],[{}],True,0),'stopped_by_policy')
 def test_zero_jobs_blocks(self):self.assertEqual(lab.final_status(10,0,[],[],[],False,0),'blocked_no_jobs_admitted')
 def test_incomplete_metrics_partial(self):self.assertEqual(lab.final_status(10,1,[],[],[],False,1),'partial_measurements')
 def test_invalid_duration(self):
  for value in (0,True,3601):
   with self.assertRaises(ValueError):lab.measure(value)
 def test_real_fixed_job(self):
  report=lab.run_fixed_job();self.assertEqual(report['iterations'],300);self.assertEqual(report['virtual_memory_limit_mib'],128);self.assertGreater(report['peak_rss_mib'],0)
 def test_unreviewed_sensor_not_used(self):
  with patch.object(lab,'temperature_sample',return_value={'readings':[{'device':'unknown','celsius':50}],'failed_reads':0,'truncated':False}):
   row=lab.observe();self.assertIsNone(row['temperature_celsius']);self.assertEqual(row['temperature']['unreviewed_readings_count'],1)
 def test_plan_no_writes_or_work(self):
  with tempfile.TemporaryDirectory() as temp,patch.object(cli,'measure') as measure,contextlib.redirect_stdout(io.StringIO()):
   output=Path(temp)/'not_created';self.assertEqual(cli.main(['--reports',str(output)]),0);measure.assert_not_called();self.assertFalse(output.exists())
if __name__=='__main__':unittest.main()

class CollectorIntegrationTests(unittest.TestCase):
 def run_virtual(self, available=1024, temperature=None, jump=False, failure=False):
  class Clock:
   mono=0;wall=1000
   def sleep(self,seconds):self.mono+=seconds;self.wall+=seconds+(100 if jump else 0)
  clock=Clock()
  def observe():return {'available_mib':available,'monitor_cpu_seconds':0.01,'monitor_rss_mib':20,
    'temperature_celsius':temperature,'temperature':{'status':'injected_test_double'},'read_errors':[]}
  with patch.object(lab.time,'monotonic',side_effect=lambda:clock.mono),patch.object(lab.time,'time',side_effect=lambda:clock.wall),patch.object(lab.time,'sleep',side_effect=clock.sleep),patch.object(lab,'observe',side_effect=observe),patch.object(lab,'run_fixed_job',side_effect=OSError('fixed failure') if failure else None,return_value={'status':'fixed_ast_completed','cpu_seconds':0.01,'peak_rss_mib':20,'elapsed_seconds':0.01,'iterations':300,'virtual_memory_limit_mib':128}) as runner:
   report=lab.measure(3,1)
  return report,runner
 def test_rate_and_scopes_applied(self):
  report,runner=self.run_virtual();self.assertEqual(report['completed_jobs'],2);self.assertEqual(runner.call_count,2)
  self.assertEqual(report['status'],'short_scope_completed_temperature_unavailable');self.assertFalse(report['host_temperature_validated']);self.assertFalse(report['slm_run'])
 def test_pressure_does_not_start_worker(self):
  report,runner=self.run_virtual(available=100);runner.assert_not_called();self.assertEqual(report['status'],'blocked_no_jobs_admitted')
 def test_clock_gap_blocks_completion(self):
  report,_=self.run_virtual(jump=True);self.assertEqual(report['status'],'failed_or_interrupted');self.assertTrue(report['observation_gaps'])
 def test_worker_failure_visible(self):
  report,_=self.run_virtual(failure=True);self.assertEqual(report['status'],'failed_or_interrupted');self.assertIn('fixed failure',report['errors'][0])
 def test_thermal_stop_does_not_start_worker(self):
  report,runner=self.run_virtual(temperature=90);runner.assert_not_called();self.assertEqual(report['status'],'stopped_by_policy')
