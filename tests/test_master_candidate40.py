"""Firmas reales y alteraciones sobre directorios temporales propios."""
import copy,io,json,os,tempfile,unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from immune_local import candidate40 as c,signed_package39 as p,update_crypto39 as k
import lab_candidate40 as cli

class CandidateTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.keys=tempfile.TemporaryDirectory(prefix='immune40-test-keys-');cls.key,_,_=k.generate_key(Path(cls.keys.name)/'keys')
  cls.blockers=json.loads((cli.ROOT/'docs/step40/blockers.json').read_text())
 @classmethod
 def tearDownClass(cls):cls.keys.cleanup()
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)/'project';self.root.mkdir()
  (self.root/'docs/step40').mkdir(parents=True)
  (self.root/'docs/step40/operator_evidence.json').write_text(json.dumps({'source':'operator_messages_summary','independently_authenticated':False}))
  (self.root/'example.py').write_text('value = 1 + 2\n');(self.root/'README.md').write_text('Solo laboratorio.\n')
  self.record=c.build_candidate(self.root,self.key,copy.deepcopy(self.blockers))
 def rewrite_signed(self,files):
  raw=p.make_package(files,c.SEQUENCE,self.key);record=copy.deepcopy(self.record);record.update(source_archive_sha256=p.sha(raw),source_files=len(files));meta=p.canonical(record)
  for name,value in [('source.zip',raw),('candidate.json',meta),('candidate.sig',k.sign(self.key,c.DOMAIN+meta))]:(self.root/'dist40'/name).write_bytes(value)
 def invalid_record(self,field,value):
  record=copy.deepcopy(self.record);record[field]=value
  with self.assertRaises(k.UpdateError):c.validate_record(record)
 def test_real_signatures(self):
  out=c.audit(self.root);self.assertEqual(out['status'],'candidate_integrity_verified_commercial_blocked')
  self.assertTrue(out['source_signature_verified']);self.assertTrue(out['candidate_record_signature_verified']);self.assertTrue(out['extra_source_files_checked'])
  self.assertFalse(out['commercial_release_ready']);self.assertEqual(len(out['blockers']),8)
 def test_modified_python(self):
  (self.root/'example.py').write_text('value = 3\n');self.assertEqual(c.audit(self.root)['source_differences'],['example.py'])
 def test_extra_python(self):
  (self.root/'extra.py').write_text('value = 0\n');self.assertEqual(c.audit(self.root)['source_differences'],['extra.py'])
 def test_extra_non_python(self):
  (self.root/'extra.bwrap').write_bytes(b'changed\x00');self.assertEqual(c.audit(self.root)['source_differences'],['extra.bwrap'])
 def test_missing_source(self):
  (self.root/'README.md').unlink();self.assertEqual(c.audit(self.root)['status'],'candidate_integrity_failed')
 def test_ignored_runtime_scope(self):
  for name in ('reports','venv','.venv','__pycache__'):
   (self.root/name).mkdir();(self.root/name/'extra.py').write_text('runtime')
  (self.root/'config.local.json').write_text('{}');self.assertEqual(c.audit(self.root)['source_differences'],[])
 def test_source_symlink(self):
  (self.root/'extra.py').symlink_to(self.root/'example.py')
  with self.assertRaises(k.UpdateError):c.audit(self.root)
 def test_directory_symlink(self):
  (self.root/'linked').symlink_to(self.root/'docs',target_is_directory=True)
  with self.assertRaises(k.UpdateError):c.audit(self.root)
 def test_source_hardlink(self):
  os.link(self.root/'example.py',self.root/'copy.py')
  with self.assertRaises(k.UpdateError):c.audit(self.root)
 def test_freeze_not_overwritten(self):
  before=(self.root/'dist40/candidate.sig').read_bytes()
  with self.assertRaises(k.UpdateError):c.build_candidate(self.root,self.key,self.blockers)
  self.assertEqual(before,(self.root/'dist40/candidate.sig').read_bytes())
 def test_signature_tampered(self):
  path=self.root/'dist40/candidate.sig';raw=path.read_bytes();path.write_bytes(bytes([raw[0]^1])+raw[1:])
  with self.assertRaises(k.UpdateError):c.audit(self.root)
 def test_archive_truncated(self):
  path=self.root/'dist40/source.zip';path.write_bytes(path.read_bytes()[:-3])
  with self.assertRaises(k.UpdateError):c.audit(self.root)
 def test_public_key_substitution(self):
  with tempfile.TemporaryDirectory() as temp:
   _,public,_=k.generate_key(Path(temp)/'keys');(self.root/'dist40/public.der').write_bytes(public.read_bytes())
  with self.assertRaises(k.UpdateError):c.audit(self.root)
 def test_extra_artifact(self):
  (self.root/'dist40/extra').write_text('extra')
  with self.assertRaises(k.UpdateError):c.audit(self.root)
 def test_metadata_changed(self):
  record=copy.deepcopy(self.record);record['blockers'][0]['reason']='Otro motivo';(self.root/'dist40/candidate.json').write_bytes(p.canonical(record))
  with self.assertRaises(k.UpdateError):c.audit(self.root)
 def test_noncanonical_record(self):
  (self.root/'dist40/candidate.json').write_text(json.dumps(self.record,indent=2))
  with self.assertRaises(k.UpdateError):c.audit(self.root)
 def test_commercial_claim(self):self.invalid_record('commercial_release_ready',True)
 def test_missing_gap(self):self.invalid_record('blockers',self.blockers[:-1])
 def test_duplicate_gap(self):self.invalid_record('blockers',[self.blockers[1]]+self.blockers[1:])
 def test_approved_gap(self):
  rows=copy.deepcopy(self.blockers);rows[0]['status']='passed';self.invalid_record('blockers',rows)
 def test_wrong_core(self):self.invalid_record('core_version','1.0.0')
 def test_missing_signed_evidence(self):
  files=c.current_sources(self.root);files.pop('docs/step40/operator_evidence.json');self.rewrite_signed(files)
  with self.assertRaises(k.UpdateError):c.audit(self.root)
 def test_evidence_never_independent(self):
  files=c.current_sources(self.root);files['docs/step40/operator_evidence.json']=p.canonical({'source':'operator_messages_summary','independently_authenticated':True});self.rewrite_signed(files)
  with self.assertRaises(k.UpdateError):c.audit(self.root)
 def receipt(self):
  return {'stage':'master_step_36d_scheduled_stack','status':'completed_48h_scheduled_scope','elapsed_monotonic_seconds':172800.1,'cycles_completed':280,'forty_eight_hours_completed':True,'errors':[],'observation_gaps':0,'source_sha256':{n:p.sha(b) for n,b in c.current_sources(self.root).items() if n.endswith('.py')},'config_sha256':p.sha(b'{}')}
 def test_local_receipt_keeps_limits(self):
  out=c.review_long_receipt(self.receipt(),c.current_sources(self.root),b'{}');self.assertEqual(out['status'],'local_periodic_receipt_fields_consistent');self.assertFalse(out['full_stack_validated']);self.assertFalse(out['independently_authenticated'])
 def test_receipt_failure_variants(self):
  for field,value in [('stage','master_step_26_soak'),('elapsed_monotonic_seconds',60),('cycles_completed',True),('errors',['failure']),('observation_gaps',1),('source_sha256',{}),('status','running'),('forty_eight_hours_completed',False),('elapsed_monotonic_seconds',float('nan'))]:
   with self.subTest(field=field,value=value):
    receipt=self.receipt();receipt[field]=value;self.assertEqual(c.review_long_receipt(receipt,c.current_sources(self.root),b'{}')['status'],'receipt_not_accepted')
 def test_receipt_config_required(self):self.assertEqual(c.review_long_receipt(self.receipt(),c.current_sources(self.root))['status'],'receipt_not_accepted')
 def test_cli_plan_no_actions(self):
  with patch.object(c,'audit',side_effect=AssertionError('No ejecutar')),redirect_stdout(io.StringIO()):self.assertEqual(cli.main([]),0)
 def test_cli_actual_audit(self):
  with patch.object(cli,'ROOT',self.root),redirect_stdout(io.StringIO()):self.assertEqual(cli.main(['--run']),0)
  out=json.loads(next((self.root/'reports').glob('*/report.json')).read_text());self.assertFalse(out['samples_executed']);self.assertFalse(out['installed_services_modified'])
 def test_cli_corruption_failure(self):
  (self.root/'example.py').write_text('changed')
  with patch.object(cli,'ROOT',self.root),redirect_stdout(io.StringIO()):self.assertEqual(cli.main(['--run']),1)
 def test_html_escape(self):
  text=cli.render({'detail':'<script>bad</script>'});self.assertNotIn('<script>',text);self.assertIn('&lt;script&gt;',text)

if __name__=='__main__':unittest.main()
