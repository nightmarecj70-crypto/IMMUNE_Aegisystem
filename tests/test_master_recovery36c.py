"""Auxiliares benignos reales y garantías de no repetir un trabajo incierto."""
import unittest
from unittest.mock import patch
from immune_local.recovery_lab import Supervisor,run_demo
class RecoveryTests(unittest.TestCase):
 def test_real_crash_timeout_and_controls(self):
  result=run_demo();self.assertEqual(result['status'],'passed_fixed_recovery');self.assertEqual(result['worker_launches'],5)
  self.assertFalse(result['installed_services_stopped']);self.assertFalse(result['production_worker_crash_recovery_validated'])
 def test_replay_never_starts_worker(self):
  s=Supervisor();s.consumed.add('uncertain')
  with patch('immune_local.recovery_lab.subprocess.Popen') as start:self.assertEqual(s.dispatch('uncertain','control')['status'],'replay_refused');start.assert_not_called()
 def test_arbitrary_action_rejected(self):
  with self.assertRaises(ValueError):Supervisor().dispatch('id','execute_file')
 def test_start_failure_consumes_job(self):
  s=Supervisor()
  with patch('immune_local.recovery_lab.subprocess.Popen',side_effect=OSError('missing')):
   with self.assertRaises(OSError):s.dispatch('uncertain','control')
  self.assertEqual(s.dispatch('uncertain','control')['status'],'replay_refused')
 def test_timeout_budget_rejected(self):
  with self.assertRaises(ValueError):Supervisor().dispatch('id','control',timeout=999)
if __name__=='__main__':unittest.main()
