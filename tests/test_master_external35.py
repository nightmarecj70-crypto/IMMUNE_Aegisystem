"""Contrastes de precompromiso: fixtures propios, no evaluación externa."""
import copy,unittest
from immune_local import blind_bench as b, external_eval as e
class EvaluationTests(unittest.TestCase):
 def setUp(self):
  self.rules={'schema':'immune-external35-v1','curator':'Fixture propio','reserved_set':'demo','minimum_scored':20,'scope':'static_python_review_signals','calibration_allowed':False}
  self.public,self.answers=b.prepare({'provenance':{'source':'test_double','author':'IMMUNE','independence_declared':False},'cases':[{'id':'C1','text':'x=1','label':'control','reason':'Aritmética fija'}]})
  self.bundle=e.predict(self.public,self.rules);self.receipt=copy.deepcopy(self.bundle['receipt'])
 def test_evaluate(self):self.assertEqual(e.evaluate(self.public,self.answers,self.bundle,self.receipt)['counts_conclusive_only']['tn'],1)
 def test_minimum_not_met(self):self.assertFalse(e.evaluate(self.public,self.answers,self.bundle,self.receipt)['minimum_scored_met'])
 def test_no_independence_claim(self):self.assertFalse(e.evaluate(self.public,self.answers,self.bundle,self.receipt)['independence_verified'])
 def test_no_release(self):self.assertFalse(e.evaluate(self.public,self.answers,self.bundle,self.receipt)['commercial_release_ready'])
 def test_protocol_changed(self):
  self.bundle['protocol']['minimum_scored']=1
  with self.assertRaises(ValueError):e.evaluate(self.public,self.answers,self.bundle,self.receipt)
 def test_prediction_changed(self):
  self.bundle['predictions']['details'][0]['signal']=True
  with self.assertRaises(ValueError):e.evaluate(self.public,self.answers,self.bundle,self.receipt)
 def test_answers_changed(self):
  self.answers['cases'][0]['label']='review'
  with self.assertRaises(ValueError):e.evaluate(self.public,self.answers,self.bundle,self.receipt)
 def test_receipt_changed(self):
  self.receipt['public_sha256']='0'*64
  with self.assertRaises(ValueError):e.evaluate(self.public,self.answers,self.bundle,self.receipt)
 def test_invalid_protocol(self):
  for key,value in (('minimum_scored',True),('minimum_scored',0),('scope','malware_detection'),('calibration_allowed',True)):
   rules={**self.rules,key:value}
   with self.assertRaises(ValueError):e.protocol(rules)
 def test_precision_undefined(self):self.assertIsNone(e.evaluate(self.public,self.answers,self.bundle,self.receipt)['metrics_conclusive_only']['precision_of_review_signal'])
if __name__=='__main__':unittest.main()
