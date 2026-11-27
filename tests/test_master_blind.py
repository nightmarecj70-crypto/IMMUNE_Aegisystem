"""Protocolo separado; no prueba independiente de precisión."""
import json,subprocess,sys,tempfile,unittest
from pathlib import Path
from immune_local import blind_bench as b

def curated():
 return {'provenance':{'source':'project_demo','author':'IMMUNE','independence_declared':False},'cases':[
 {'id':'X1','text':'def f(value):\n return eval(value)\n','label':'review','reason':'Entrada variable.'},
 {'id':'X2','text':'def add(a,b):\n return a+b\n','label':'control','reason':'Aritmética.'},
 {'id':'X3','text':'def f(callback):\n return callback()\n','label':'ambiguous','reason':'Identidad desconocida.'}]}
class BlindTests(unittest.TestCase):
 def setUp(self):self.p,self.a=b.prepare(curated());self.r=b.predict(self.p)
 def test_public_without_labels(self):self.assertTrue(all(set(x)=={'id','text'} for x in self.p['cases']))
 def test_counts(self):self.assertEqual(b.score(self.p,self.a,self.r)['counts_conclusive_only'],{'tp':1,'fp':0,'tn':1,'fn':0})
 def test_ambiguous_excluded(self):self.assertEqual(b.score(self.p,self.a,self.r)['excluded'],['X3'])
 def test_independence_not_proof(self):
  c=curated();c['provenance']['independence_declared']=True;p,a=b.prepare(c)
  self.assertFalse(b.score(p,a,b.predict(p))['independence_verified'])
 def test_labels_changed(self):
  self.a['cases'][0]['label']='control'
  with self.assertRaises(ValueError):b.score(self.p,self.a,self.r)
 def test_source_changed(self):
  self.p['cases'][0]['text']='x=1'
  with self.assertRaises(ValueError):b.score(self.p,self.a,self.r)
 def test_code_changed(self):
  self.r['code_sha256']={}
  with self.assertRaises(ValueError):b.score(self.p,self.a,self.r)
 def test_missing_case(self):
  self.r['details'].pop()
  with self.assertRaises(ValueError):b.score(self.p,self.a,self.r)
 def test_duplicate_result(self):
  self.r['details'].append(self.r['details'][0])
  with self.assertRaises(ValueError):b.score(self.p,self.a,self.r)
 def test_bad_label(self):
  c=curated();c['cases'][0]['label']='safe'
  with self.assertRaises(ValueError):b.prepare(c)
 def test_label_in_public_rejected(self):
  self.p['cases'][0]['label']='review'
  with self.assertRaises(ValueError):b.predict(self.p)
 def test_oversize(self):
  self.p['cases'][0]['text']='a'*8193
  with self.assertRaises(ValueError):b.predict(self.p)
 def test_bad_id(self):
  self.p['cases'][0]['id']='../x'
  with self.assertRaises(ValueError):b.predict(self.p)
 def test_error_preserved(self):
  def fail(text):raise ValueError('boom')
  r=b.score(self.p,self.a,b.predict(self.p,fail));self.assertEqual(r['scored'],0);self.assertEqual(len(r['excluded']),3)
 def test_partial_not_scored(self):
  def partial(text):return {'operations':[{}],'status':'review','limitations':['unknown']}
  r=b.score(self.p,self.a,b.predict(self.p,partial));self.assertEqual(r['scored'],0);self.assertIn('X2',r['controls_with_signal'])
 def test_partial_not_hidden(self):
  self.r['details'][2]['partial']=False
  with self.assertRaises(ValueError):b.score(self.p,self.a,self.r)
 def test_inconsistent_signal(self):
  self.r['details'][0]['signal']=False
  with self.assertRaises(ValueError):b.score(self.p,self.a,self.r)
 def test_not_executed(self):self.assertFalse(self.r['samples_executed']);self.assertFalse(self.r['slm_run'])
 def test_no_overwrite(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'x';b.save(p,{})
   with self.assertRaises(FileExistsError):b.save(p,{})
 def test_duplicate_json(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'x';p.write_text('{"x":1,"x":2}')
   with self.assertRaises(ValueError):b.load(p)
 def test_html_escaped(self):self.assertIn('&lt;script&gt;',b.report_html({'x':'<script>'}))
 def test_cli_real(self):
  root=Path(__file__).resolve().parents[1]
  with tempfile.TemporaryDirectory() as tmp:
   d=Path(tmp);(d/'c.json').write_text(json.dumps(curated()))
   commands=[['prepare','--curated',str(d/'c.json'),'--out',str(d/'sealed')],['predict','--public',str(d/'sealed/public.json'),'--out',str(d/'pred')],['score','--public',str(d/'sealed/public.json'),'--answers',str(d/'sealed/answers.private.json'),'--predictions',str(d/'pred/predictions.json'),'--out',str(d/'report')]]
   for command in commands:
    r=subprocess.run([sys.executable,str(root/'lab_blind.py'),*command],capture_output=True,timeout=70);self.assertEqual(r.returncode,0,r.stdout+r.stderr)
   self.assertEqual(b.load(d/'report/report.json')['total'],3)
if __name__=='__main__':unittest.main()
