"""Congelación y rechazo de aprobación comercial sin respaldo."""
import hashlib,json,tempfile,unittest
from pathlib import Path
from immune_local.release_audit import REQUIRED_GAPS,validate_record,source_snapshot,audit

def record():return {'schema':'immune-lab-rc-v1','candidate_id':'IMMUNE-Linux-lab-rc1','core_version':'0.8.0','distribution':'laboratory_candidate','commercial_release_ready':False,'evidence':[{'source':'test_double'}],'blockers':[{'id':k,'status':'pending','reason':'Sin validar.'} for k in sorted(REQUIRED_GAPS)]}
class ReleaseTests(unittest.TestCase):
    def test_valid_record(self):self.assertTrue(validate_record(record()))
    def test_true_rejected(self):
        r=record();r['commercial_release_ready']=True
        with self.assertRaises(ValueError):validate_record(r)
    def test_missing_blocker(self):
        r=record();r['blockers'].pop()
        with self.assertRaises(ValueError):validate_record(r)
    def test_duplicate_blocker(self):
        r=record();r['blockers'][1]=r['blockers'][0]
        with self.assertRaises(ValueError):validate_record(r)
    def test_false_pass_rejected(self):
        r=record();r['blockers'][0]['status']='passed'
        with self.assertRaises(ValueError):validate_record(r)
    def test_empty_evidence(self):
        r=record();r['evidence']=[]
        with self.assertRaises(ValueError):validate_record(r)
    def test_bad_version(self):
        r=record();r['core_version']='1.0.0'
        with self.assertRaises(ValueError):validate_record(r)
    def test_bad_distribution(self):
        r=record();r['distribution']='commercial'
        with self.assertRaises(ValueError):validate_record(r)
    def test_extra_fields(self):
        r=record();r['approved']=True
        with self.assertRaises(ValueError):validate_record(r)
    def setup_tree(self,root):
        (root/'core.py').write_text('# Fijo benigno\n');(root/'candidate_record.json').write_text(json.dumps(record()))
        (root/'frozen_sources.json').write_text(json.dumps(source_snapshot(root)))
        self.manifest(root)
    def manifest(self,root):
        rows=[hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.name for p in sorted(root.iterdir()) if p.is_file() and p.name!='MANIFEST.sha256']
        (root/'MANIFEST.sha256').write_text('\n'.join(rows)+'\n')
    def test_audit_real(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.setup_tree(root);r=audit(root)
            self.assertEqual(r['status'],'laboratory_candidate_verified_commercial_blocked');self.assertFalse(r['commercial_release_ready']);self.assertFalse(r['release_signed'])
    def test_source_changed(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.setup_tree(root);(root/'core.py').write_text('changed');self.assertEqual(audit(root)['status'],'integrity_failed')
    def test_new_python_detected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.setup_tree(root);(root/'extra.py').write_text('# Nuevo\n');self.assertIn('extra.py',audit(root)['source_differences'])
    def test_rehashed_source_still_differs_from_freeze(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.setup_tree(root);(root/'core.py').write_text('changed');self.manifest(root);self.assertEqual(audit(root)['status'],'integrity_failed')
    def test_runtime_python_excluded(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.setup_tree(root);(root/'reports').mkdir();(root/'reports/fixture.py').write_text('text');self.assertEqual(len(source_snapshot(root)),1)
    def test_removed_source_detected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.setup_tree(root);(root/'core.py').unlink();self.assertIn('core.py',audit(root)['source_differences'])
if __name__=='__main__':unittest.main()
