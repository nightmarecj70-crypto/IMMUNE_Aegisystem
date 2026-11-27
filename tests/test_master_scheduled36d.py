"""Puertas de evidencia; no sustituyen una ejecución de motores reales."""
import unittest
from immune_local.scheduled_soak import classification,pilot_valid,gap_detail
class ScheduledTests(unittest.TestCase):
 def test_gap_details(self):
  self.assertIsNone(gap_detail(2,2,'idle'))
  for monotonic,wall in [(21,21),(2,40),(2,-1)]:
   with self.subTest(monotonic=monotonic,wall=wall):
    event=gap_detail(monotonic,wall,'cycle_running')
    self.assertFalse(event['cause_verified']);self.assertEqual(event['phase'],'cycle_running')
 def test_short(self):self.assertEqual(classification(300,2,[],0,False),'short_scheduled_scope_completed')
 def test_long(self):self.assertEqual(classification(172800,2,[],0,False),'completed_48h_scheduled_scope')
 def test_short_not_long(self):self.assertNotEqual(classification(172799,2,[],0,False),'completed_48h_scheduled_scope')
 def test_gap(self):self.assertEqual(classification(172800,2,[],1,False),'failed_or_interrupted')
 def test_error(self):self.assertEqual(classification(172800,2,['error'],0,False),'failed_or_interrupted')
 def test_cancel(self):self.assertEqual(classification(172800,2,[],0,True),'cancelled')
 def test_insufficient(self):self.assertEqual(classification(300,1,[],0,False),'insufficient_cycles')
 def test_pilot_gate(self):
  data={'status':'short_scheduled_scope_completed','requested_seconds':300,'cycles_completed':2,'source_sha256':{'x':'y'},'config_sha256':'z','errors':[],'observation_gaps':0}
  self.assertTrue(pilot_valid(data,{'x':'y'},'z'))
  for key,value in [('status','running'),('requested_seconds',60),('cycles_completed',1),('errors',['failure']),('observation_gaps',1)]:
   with self.subTest(key=key):self.assertFalse(pilot_valid(dict(data,**{key:value}),{'x':'y'},'z'))
  self.assertFalse(pilot_valid(data,{},'z'));self.assertFalse(pilot_valid(data,{'x':'y'},'other'))
if __name__=='__main__':unittest.main()
