"""Firmas reales; fallos en archivos y almacenes benignos temporales propios."""
import base64
import contextlib
import io
import json
from pathlib import Path
import sqlite3
import stat
import subprocess
import tempfile
import unittest
import warnings
from unittest.mock import patch
import zipfile
from immune_local import update_crypto39 as crypto
from immune_local import signed_package39 as package
from immune_local import update_store39 as store
from immune_local.update_demo39 import run_demo
import lab_update39 as cli

class UpdateTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.keys=tempfile.TemporaryDirectory(prefix='immune39-test-keys-');root=Path(cls.keys.name)
  cls.key1,cls.pub1,cls.id1=crypto.generate_key(root/'one')
  cls.key2,cls.pub2,cls.id2=crypto.generate_key(root/'two')
  cls.der1=crypto.read_file(cls.pub1,128);cls.der2=crypto.read_file(cls.pub2,128)
 @classmethod
 def tearDownClass(cls):cls.keys.cleanup()
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(prefix='immune39-test-');self.addCleanup(self.temp.cleanup)
  self.folder=Path(self.temp.name);self.root=self.folder/'store';store.init_store(self.root,self.der1)
  self.trust=store.load_trust(self.root)
 def bundle(self,sequence=1,key=None,schema=1):return package.make_package({'control.txt':b'IMMUNE39 fixed benign data'},sequence,key or self.key1,schema)
 def archive(self,raw,name='package.zip'):
  path=self.folder/name;path.write_bytes(raw);return path
 def edited(self,raw,edits=None,extra=None,duplicate=False,symlink=False):
  output=io.BytesIO()
  with zipfile.ZipFile(io.BytesIO(raw)) as old,zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as new:
   for name in old.namelist():
    content=(edits or {}).get(name,old.read(name))
    if symlink and name.startswith('payload/'):
     info=zipfile.ZipInfo(name);info.create_system=3;info.external_attr=(stat.S_IFLNK|0o777)<<16;new.writestr(info,content)
    else:new.writestr(name,content)
   if extra:new.writestr(*extra)
   if duplicate:
    with warnings.catch_warnings():warnings.simplefilter('ignore');new.writestr('manifest.json',old.read('manifest.json'))
  return output.getvalue()
 def metadata_edit(self,callback):
  raw=self.bundle()
  with zipfile.ZipFile(io.BytesIO(raw)) as z:manifest=json.loads(z.read('manifest.json'))
  callback(manifest);meta=package.canonical(manifest)
  return self.edited(raw,{'manifest.json':meta,'signature.ed25519':crypto.sign(self.key1,package.DOMAIN+meta)})
 def activate(self,sequence):return store.install(self.root,self.archive(self.bundle(sequence),str(sequence)+'.zip'))
 def test_openssl_timeout_is_blocked(self):
  with patch.object(crypto.subprocess,'run',side_effect=subprocess.TimeoutExpired('openssl',10)):
   with self.assertRaises(crypto.UpdateError):crypto.openssl(['version'])
 def test_missing_openssl_is_blocked(self):
  with patch.object(crypto.subprocess,'run',side_effect=FileNotFoundError('openssl')):
   with self.assertRaises(crypto.UpdateError):crypto.openssl(['version'])
 def test_valid_signature_and_payload(self):
  m,files=package.verify_package(self.bundle(),self.trust);self.assertEqual(m['sequence'],1);self.assertEqual(files['control.txt'],b'IMMUNE39 fixed benign data')
 def test_wrong_signature_rejected(self):
  raw=self.bundle();changed=self.edited(raw,{'signature.ed25519':b'x'*64})
  with self.assertRaises(crypto.UpdateError):package.verify_package(changed,self.trust)
 def test_unknown_key_rejected(self):
  with self.assertRaises(crypto.UpdateError):package.verify_package(self.bundle(key=self.key2),self.trust)
 def test_revoked_key_rejected(self):
  trust=dict(self.trust,revoked=[self.id1])
  with self.assertRaises(crypto.UpdateError):package.verify_package(self.bundle(),trust)
 def test_payload_tampering_rejected(self):
  raw=self.edited(self.bundle(),{'payload/control.txt':b'changed benign text'})
  with self.assertRaises(crypto.UpdateError):package.verify_package(raw,self.trust)
 def test_metadata_tampering_rejected(self):
  raw=self.bundle()
  with zipfile.ZipFile(io.BytesIO(raw)) as z:m=json.loads(z.read('manifest.json'))
  m['sequence']=99;raw=self.edited(raw,{'manifest.json':package.canonical(m)})
  with self.assertRaises(crypto.UpdateError):package.verify_package(raw,self.trust)
 def test_truncated_archive_rejected(self):
  with self.assertRaises(crypto.UpdateError):package.verify_package(self.bundle()[:-4],self.trust)
 def test_traversal_rejected_before_extract(self):
  raw=self.metadata_edit(lambda m:m['files'][0].update(path='../outside.txt'))
  with self.assertRaises(crypto.UpdateError):package.verify_package(raw,self.trust)
  self.assertFalse((self.folder/'outside.txt').exists())
 def test_extra_file_rejected(self):
  raw=self.edited(self.bundle(),extra=('payload/extra.txt',b'benign'))
  with self.assertRaises(crypto.UpdateError):package.verify_package(raw,self.trust)
 def test_duplicate_member_rejected(self):
  with self.assertRaises(crypto.UpdateError):package.verify_package(self.edited(self.bundle(),duplicate=True),self.trust)
 def test_symlink_member_rejected(self):
  with self.assertRaises(crypto.UpdateError):package.verify_package(self.edited(self.bundle(),symlink=True),self.trust)
 def test_oversize_signed_file_rejected(self):
  raw=self.metadata_edit(lambda m:m['files'][0].update(size=package.MAX_FILE+1))
  with self.assertRaises(crypto.UpdateError):package.verify_package(raw,self.trust)
 def test_archive_budget(self):
  with self.assertRaises(crypto.UpdateError):package.checked_zip(b'x'*(package.MAX_ARCHIVE+1))
 def test_sequence_must_be_integer_not_bool(self):
  with self.assertRaises(crypto.UpdateError):self.bundle(True)
 def test_install_data_not_executed(self):
  result=self.activate(1);self.assertEqual(result['status'],'activated_laboratory_copy');self.assertFalse(result['payload_executed']);self.assertFalse(result['installed_service_modified'])
 def test_repeated_package_rejected(self):
  self.activate(1)
  with self.assertRaises(crypto.UpdateError):store.install(self.root,self.archive(self.bundle()))
  self.assertEqual(store.status(self.root)['state']['highest_sequence'],1)
 def test_rollback_keeps_highest_counter(self):
  self.activate(1);self.activate(2);result=store.rollback(self.root)
  self.assertEqual(result['restored_sequence'],1);self.assertEqual(store.status(self.root)['state']['highest_sequence'],2)
  with self.assertRaises(crypto.UpdateError):store.install(self.root,self.archive(self.bundle(2)))
 def test_no_previous_rollback_refused(self):
  self.activate(1)
  with self.assertRaises(crypto.UpdateError):store.rollback(self.root)
 def test_incompatible_install_keeps_old_state(self):
  before=crypto.read_file(self.root/'state.json',4096)
  with self.assertRaises(crypto.UpdateError):store.install(self.root,self.archive(self.bundle(1,schema=2)))
  self.assertEqual(before,crypto.read_file(self.root/'state.json',4096))
 def test_rollback_checks_sqlite_schema(self):
  self.activate(1);self.activate(2)
  db=sqlite3.connect(self.root/'lab_data.sqlite3');db.execute('PRAGMA user_version=2');db.close()
  before=crypto.read_file(self.root/'state.json',4096)
  with self.assertRaises(crypto.UpdateError):store.rollback(self.root)
  self.assertEqual(before,crypto.read_file(self.root/'state.json',4096))
 def test_installed_payload_tamper_blocks_restore(self):
  one=self.activate(1);self.activate(2)
  (self.root/'releases'/one['release_id']/'files/control.txt').write_bytes(b'changed benign fixture')
  with self.assertRaises(crypto.UpdateError):store.rollback(self.root)
 def test_failure_before_commit_preserves_pointer_and_data(self):
  self.activate(1);before=crypto.read_file(self.root/'state.json',4096);db_before=crypto.read_file(self.root/'lab_data.sqlite3',1024**2)
  with patch.object(store,'atomic_json',side_effect=OSError('injected failure before commit')):
   with self.assertRaises(OSError):store.install(self.root,self.archive(self.bundle(2)))
  self.assertEqual(before,crypto.read_file(self.root/'state.json',4096));self.assertEqual(db_before,crypto.read_file(self.root/'lab_data.sqlite3',1024**2))
 def test_failure_during_staging_keeps_pointer(self):
  self.activate(1);before=crypto.read_file(self.root/'state.json',4096)
  with patch.object(store,'write_new',side_effect=OSError('injected staging failure')):
   with self.assertRaises(OSError):store.install(self.root,self.archive(self.bundle(2)))
  self.assertEqual(before,crypto.read_file(self.root/'state.json',4096));self.assertFalse(list((self.root/'releases').glob('staging39-*')))
 def test_exclusive_update_lock(self):
  with store.locked(self.root):
   with self.assertRaises(crypto.UpdateError):self.activate(1)
 def rotation(self,key=None,revoke=()):return store.rotation_packet(self.root,key or self.key1,self.der2,revoke)
 def test_signed_rotation_then_new_package(self):
  store.apply_rotation(self.root,self.rotation(revoke=[self.id1]))
  result=store.install(self.root,self.archive(self.bundle(1,key=self.key2)));self.assertEqual(result['sequence'],1)
 def test_rotation_replay_refused(self):
  packet=self.rotation();store.apply_rotation(self.root,packet)
  with self.assertRaises(crypto.UpdateError):store.apply_rotation(self.root,packet)
 def test_unauthorized_rotation_refused(self):
  with self.assertRaises(crypto.UpdateError):store.apply_rotation(self.root,self.rotation(self.key2))
 def test_old_key_after_revocation_refused(self):
  store.apply_rotation(self.root,self.rotation(revoke=[self.id1]))
  with self.assertRaises(crypto.UpdateError):package.verify_package(self.bundle(),store.load_trust(self.root))
 def test_no_private_key_in_bundle(self):
  raw=self.bundle();secret=crypto.read_file(self.key1,2048,True)
  with zipfile.ZipFile(io.BytesIO(raw)) as z:
   self.assertFalse(any(name.endswith(('.pem','.key')) for name in z.namelist()))
   self.assertFalse(any(secret in z.read(name) for name in z.namelist()))
 def test_private_key_header_rejected(self):
  with self.assertRaises(crypto.UpdateError):package.make_package({'secret.txt':b'-----BEGIN '+b'PRIVATE KEY-----\n'},1,self.key1)
 def test_private_key_inside_project_refused(self):
  with self.assertRaises(crypto.UpdateError):crypto.generate_key(cli.ROOT/'never-create-keys39')
 def test_parent_segments_cannot_put_keys_inside_project(self):
  path=cli.ROOT.parent/'uncreated39'/'..'/cli.ROOT.name/'never-create-keys39'
  with self.assertRaises(crypto.UpdateError):crypto.generate_key(path)
 def test_wrong_public_key_type_refused(self):
  with self.assertRaises(crypto.UpdateError):crypto.public_id(b'RSA public key')
 def test_initialization_preserves_nonempty_directory(self):
  directory=self.folder/'existing';directory.mkdir(mode=0o700);(directory/'keep.txt').write_text('fixed control')
  with self.assertRaises(crypto.UpdateError):store.init_store(directory,self.der1)
  self.assertEqual((directory/'keep.txt').read_text(),'fixed control')
 def test_duplicate_json_rejected(self):
  with self.assertRaises(crypto.UpdateError):package.strict_json(b'{"sequence":1,"sequence":2}')
 def test_noncanonical_signed_json_rejected(self):
  raw=self.bundle()
  with zipfile.ZipFile(io.BytesIO(raw)) as z:meta=json.dumps(json.loads(z.read('manifest.json')),indent=2).encode()
  changed=self.edited(raw,{'manifest.json':meta,'signature.ed25519':crypto.sign(self.key1,package.DOMAIN+meta)})
  with self.assertRaises(crypto.UpdateError):package.verify_package(changed,self.trust)
 def test_source_collection_excludes_keys_and_local_settings(self):
  source=self.folder/'source';source.mkdir();(source/'ok.py').write_text('value=1\n');(source/'private.pem').write_text('not a real key');(source/'config.local.json').write_text('{}');(source/'reports').mkdir();(source/'reports/old.txt').write_text('history');(source/'dist39').mkdir();(source/'dist39/receipt.json').write_text('{}');(source/'MANIFEST.sha256').write_text('historical manifest')
  with patch.object(cli,'ROOT',source):self.assertEqual(set(cli.source_files()),{'ok.py'})
 def test_python_init_filename_allowed(self):
  raw=package.make_package({'immune_local/__init__.py':b'# fixed data\n'},1,self.key1)
  self.assertIn('immune_local/__init__.py',package.verify_package(raw,self.trust)[1])
 def test_plan_does_not_generate_keys(self):
  with patch.object(crypto,'generate_key') as keygen,contextlib.redirect_stdout(io.StringIO()):
   self.assertEqual(cli.main(['plan']),0);keygen.assert_not_called()
 def test_root_cli_refused(self):
  with patch.object(cli.os,'geteuid',return_value=0),contextlib.redirect_stdout(io.StringIO()):self.assertEqual(cli.main(['demo','--reports',str(self.folder/'not-created')]),1)
  self.assertFalse((self.folder/'not-created').exists())
 def test_real_fixed_demo(self):
  folder=self.folder/'demo';folder.mkdir(mode=0o700);report=run_demo(folder)
  self.assertEqual(report['status'],'passed_fixed_laboratory_demo');self.assertTrue(all(report['checks'].values()));self.assertFalse(report['commercial_release_ready']);self.assertFalse(report['production_update_validated'])

if __name__=='__main__':unittest.main()
