"""Memoria contextual: cambios, caducidad y aprobación explícita."""
import tempfile,unittest
from immune_local.browser_context import ContextMemory,SNAPSHOT,fingerprint
class MemoryTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.now=100.;self.m=ContextMemory(self.temp.name,lambda:self.now)
 def tearDown(self):self.m.close();self.temp.cleanup()
 def approve(self):return self.m.approve(fingerprint(SNAPSHOT),True,60)
 def test_initial_review(self):self.assertFalse(self.m.review()['repeat_prompt_suppressed'])
 def test_explicit_approval(self):self.assertTrue(self.approve()['repeat_prompt_suppressed'])
 def test_no_automatic_approval(self):
  with self.assertRaises(ValueError):self.m.approve(fingerprint(SNAPSHOT))
 def test_hash_mismatch(self):
  with self.assertRaises(ValueError):self.m.approve('0'*64,True)
 def test_expiry(self):self.approve();self.now=160;self.assertFalse(self.m.review()['repeat_prompt_suppressed'])
 def test_clock_backwards(self):self.approve();self.now=99;self.assertFalse(self.m.review()['repeat_prompt_suppressed'])
 def test_content_changed(self):self.approve();self.assertFalse(self.m.review(b'changed')['repeat_prompt_suppressed'])
 def test_other_origin_resource_policy(self):
  self.approve()
  for kw in ({'origin':'https://pinterest.com'},{'resource':'/submit'},{'policy':'other'}):self.assertFalse(self.m.review(**kw)['repeat_prompt_suppressed'])
 def test_revoke(self):self.approve();self.assertFalse(self.m.revoke()['repeat_prompt_suppressed'])
 def test_ttl_limits(self):
  for ttl in (0,3601,True,1.5):
   with self.assertRaises(ValueError):self.m.approve(fingerprint(SNAPSHOT),True,ttl)
 def test_reads_do_not_write(self):
  self.approve();before=self.m.db.total_changes;self.m.review();self.assertEqual(before,self.m.db.total_changes)
 def test_persistent(self):
  self.approve();self.m.close();self.m=ContextMemory(self.temp.name,lambda:self.now);self.assertTrue(self.m.review()['repeat_prompt_suppressed'])
if __name__=='__main__':unittest.main()
