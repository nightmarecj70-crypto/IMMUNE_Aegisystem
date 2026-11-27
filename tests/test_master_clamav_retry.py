"""Actualización concurrente simulada; no se usan red ni motores reales."""
import hashlib
import unittest
from unittest.mock import patch
from immune_local import clamav_validation as v
class Journal:
 def __init__(self):self.events=[]
 def append(self,kind,data):self.events.append((kind,data))
class Result:
 def __init__(self,data):self.data=data
 def to_dict(self):return self.data
class Scanner:
 def __init__(self,versions,statuses=None):self.versions=versions;self.calls=0;self.statuses=statuses or {}
 def scan(self,sample):
  n=self.calls;self.calls+=1;eicar=sample==v.EICAR
  return Result({'status':self.statuses.get(n,'matched' if eicar else 'no_match'),
   'sha256':hashlib.sha256(sample).hexdigest(),'signature':'Eicar-Test-Signature' if eicar else '',
   'version':'ClamAV 1/'+self.versions[n]+'/test','detail':''})
class RetryTests(unittest.TestCase):
 def evaluate(self,versions,snapshots=None,statuses=None):
  scanner=Scanner(versions,statuses);journal=Journal()
  with patch.object(v,'database_snapshot',side_effect=snapshots) if snapshots else patch.object(v,'database_snapshot',return_value={'files':[1],'errors':[]}):
   with patch.object(v.time,'sleep') as sleep:r=v.evaluate(scanner,journal,'injected_test_double')
  return r,scanner,journal,sleep
 def test_stable_no_retry(self):
  r,s,_,wait=self.evaluate(['1','1']);self.assertEqual(r['status'],'passed');self.assertEqual(s.calls,2);wait.assert_not_called()
 def test_changed_then_stable_history(self):
  r,s,j,wait=self.evaluate(['1','2','2','2']);self.assertEqual(r['status'],'passed');self.assertEqual(s.calls,4)
  self.assertEqual([x['status'] for x in r['attempts']],['inconclusive','passed'])
  self.assertIn('database_consistency_retry',[k for k,_ in j.events]);wait.assert_called_once_with(2)
 def test_persistent_change_blocks(self):
  r,s,_,_=self.evaluate(['1','2','3','4']);self.assertEqual(r['status'],'inconclusive');self.assertEqual(s.calls,4)
 def test_metadata_change_then_stable(self):
  r,_,_,_=self.evaluate(['1']*4,[{'files':[1]},{'files':[2]},{'files':[2]},{'files':[2]}]);self.assertEqual(r['status'],'passed');self.assertEqual(r['attempt_count'],2)
 def test_errors_not_retried(self):
  for statuses,expected in [({0:'error'},'inconclusive'),({1:'no_match'},'failed'),({0:'matched'},'failed'),({0:'unavailable'},'unavailable')]:
   with self.subTest(statuses=statuses):
    r,s,_,wait=self.evaluate(['1','2'],statuses=statuses);self.assertEqual(r['status'],expected);self.assertEqual(s.calls,2);wait.assert_not_called()
 def test_unreadable_metadata_blocks(self):
  r,s,_,_=self.evaluate(['1','1'],[{'files':[1],'errors':['denied']}]*2);self.assertEqual(r['status'],'inconclusive');self.assertEqual(s.calls,2)
 def test_failed_retry_audit_stops(self):
  scanner=Scanner(['1','2','2','2']);journal=Journal()
  def append(kind,data):
   if kind=='database_consistency_retry':raise OSError('disk full')
  with patch.object(v,'database_snapshot',return_value={'files':[1]}),patch.object(journal,'append',side_effect=append):
   with self.assertRaises(OSError):v.evaluate(scanner,journal)
  self.assertEqual(scanner.calls,2)
if __name__=='__main__':unittest.main()
