"""No presentar parcial o caída como pila validada."""
import unittest
from immune_local.stack_short import summarize
class StackTests(unittest.TestCase):
 def setUp(self):self.report={'status':'completed_requested_fixtures','code_unchanged':True};self.broker={'responsive':True,'sandbox_available':True}
 def test_short_completion(self):self.assertEqual(summarize(self.report,self.broker,self.broker)['status'],'short_scope_completed')
 def test_missing_engine(self):self.report['status']='partial';self.assertEqual(summarize(self.report,self.broker,self.broker)['status'],'blocked_or_partial')
 def test_code_changed(self):self.report['code_unchanged']=False;self.assertEqual(summarize(self.report,self.broker,self.broker)['status'],'blocked_or_partial')
 def test_broker_failure(self):self.assertEqual(summarize(self.report,self.broker,{'responsive':False})['status'],'blocked_or_partial')
 def test_sandbox_missing(self):self.broker['sandbox_available']=False;self.assertEqual(summarize(self.report,self.broker,self.broker)['status'],'blocked_or_partial')
 def test_no_full_stack_claim(self):
  r=summarize(self.report,self.broker,self.broker)
  for key in ('actual_browser_exercised','continuous_service_workload','forty_eight_hours_completed','commercial_release_ready'):self.assertFalse(r[key])
if __name__=='__main__':unittest.main()
