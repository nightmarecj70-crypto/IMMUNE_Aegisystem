"""Validar fuentes y modo plan; nunca instalar servicios ni cuentas en pruebas."""
import hashlib,importlib.util,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

spec=importlib.util.spec_from_file_location('install32',Path(__file__).resolve().parents[1]/'scripts/install_service32.py')
installer=importlib.util.module_from_spec(spec);spec.loader.exec_module(installer)

class InstallTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        (self.root/'immune_local').mkdir();(self.root/'deploy').mkdir()
        for name in ('service_entry.py','service_immune.py','deploy/immune-lab32.service','immune_local/__init__.py'):(self.root/name).write_bytes(b'benign')
        self.manifest()
    def tearDown(self):self.tmp.cleanup()
    def manifest(self):
        files=[p for p in self.root.rglob('*') if p.is_file() and p.name!='CHECKSUMS32.sha256']
        (self.root/'CHECKSUMS32.sha256').write_text(''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+str(p.relative_to(self.root))+'\n' for p in files))
    def test_verified_sources(self):self.assertEqual(len(installer.source_files(self.root)),4)
    def test_changed_sources_rejected(self):
        (self.root/'service_entry.py').write_bytes(b'changed')
        with self.assertRaises(ValueError):installer.source_files(self.root)
    def test_symlink_rejected(self):
        (self.root/'service_entry.py').unlink();(self.root/'service_entry.py').symlink_to(self.root/'service_immune.py')
        with self.assertRaises(ValueError):installer.source_files(self.root)
    def test_exclusive_write_preserves_existing(self):
        path=self.root/'existing';path.write_bytes(b'benign')
        with self.assertRaises(FileExistsError):installer.write_new(path,b'changed')
        self.assertEqual(path.read_bytes(),b'benign')
    def test_plan_never_runs_system_commands(self):
        with patch('sys.argv',['install','--operator','normal']),patch.object(installer.pwd,'getpwnam',return_value=SimpleNamespace(pw_uid=1000)),patch.object(installer.subprocess,'run') as run:
            self.assertEqual(installer.main(),0);run.assert_not_called()
    def test_root_operator_rejected(self):
        with patch('sys.argv',['install','--operator','root']),patch.object(installer.pwd,'getpwnam',return_value=SimpleNamespace(pw_uid=0)):
            with self.assertRaises(ValueError):installer.main()
if __name__=='__main__':unittest.main()
