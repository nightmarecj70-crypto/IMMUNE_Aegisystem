"""Comprobar integridad y rechazo de afirmaciones sin respaldo."""
import hashlib,tempfile,unittest
from pathlib import Path
from immune_local.package_audit import verify,check_record
class PackageTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        (self.root/'code.py').write_text('# ejemplo benigno\n');self.manifest(hashlib.sha256((self.root/'code.py').read_bytes()).hexdigest()+'  code.py\n')
    def manifest(self,text):(self.root/'MANIFEST.sha256').write_text(text)
    def test_verified(self):self.assertEqual(verify(self.root)['status'],'verified_listed_files')
    def test_changed(self):
        (self.root/'code.py').write_text('changed');self.assertEqual(verify(self.root)['status'],'failed')
    def test_missing(self):
        self.manifest('0'*64+'  missing.py\n');self.assertEqual(verify(self.root)['errors'][0]['reason'],'missing')
    def test_parent_path(self):
        self.manifest('0'*64+'  ../outside\n')
        with self.assertRaises(ValueError):verify(self.root)
    def test_absolute_path(self):
        self.manifest('0'*64+'  /outside\n')
        with self.assertRaises(ValueError):verify(self.root)
    def test_duplicate(self):
        self.manifest((self.root/'MANIFEST.sha256').read_text()*2)
        with self.assertRaises(ValueError):verify(self.root)
    def test_bad_hash(self):
        self.manifest('X'*64+'  code.py\n')
        with self.assertRaises(ValueError):verify(self.root)
    def test_empty(self):
        self.manifest('')
        with self.assertRaises(ValueError):verify(self.root)
    def test_symlink(self):
        (self.root/'link').symlink_to('code.py');self.manifest('0'*64+'  link\n')
        with self.assertRaises(ValueError):verify(self.root)
    def test_directory(self):
        (self.root/'dir').mkdir();self.manifest('0'*64+'  dir\n')
        with self.assertRaises(ValueError):verify(self.root)
    def test_backslash(self):
        self.manifest('0'*64+'  a\\b\n')
        with self.assertRaises(ValueError):verify(self.root)
    def test_unlisted_not_claimed(self):
        (self.root/'extra').write_text('extra');self.assertFalse(verify(self.root)['unlisted_files_checked'])
    def test_no_certification(self):self.assertFalse(verify(self.root)['commercial_release_ready']);self.assertFalse(verify(self.root)['authorship_authenticated'])
    def record(self):return dict(stage='master_step_28_documented_prototype',distribution='laboratory_prototype',core_version='0.8.0',commercial_release_ready=False,independent_bench_completed=False,full_stack_48h_validated=False,evidence=['user_report'],pending=['external_bench'])
    def test_record(self):self.assertEqual(check_record(self.record())['status'],'record_consistent')
    def test_false_commercial_claim(self):
        r=self.record();r['commercial_release_ready']=True
        with self.assertRaises(ValueError):check_record(r)
    def test_missing_pending(self):
        r=self.record();r['pending']=[]
        with self.assertRaises(ValueError):check_record(r)
if __name__=='__main__':unittest.main()
