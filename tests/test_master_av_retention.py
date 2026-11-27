"""Dobles de ClamAV y archivos de laboratorio; ninguna muestra se ejecuta."""
import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from immune_local.av_retention import RetentionVault, evaluate, valid_signature
from immune_local.clamav import ScanResult
from immune_local.clamav_validation import EICAR, CONTROL
from lab_av_retention import run_demo, render


class Scanner:
    def __init__(self, status='matched', signature='Win.Test.EICAR_HDB-1', bad_hash=False, version='ClamAV test'):
        self.status=status; self.signature=signature; self.bad_hash=bad_hash; self.version=version
    def scan(self, data):
        return ScanResult(self.status, '0'*64 if self.bad_hash else hashlib.sha256(data).hexdigest(),
                          self.signature, version=self.version)


class FlowTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.root=Path(self.temp.name)
        self.vault=RetentionVault(self.root/'state')
    def tearDown(self):
        self.vault.close(); self.temp.cleanup()
    def test_signature_retains_copy(self):
        r=evaluate(EICAR,self.vault,scanner=Scanner())
        self.assertEqual(r['decision'],'signature_snapshot_retained')
        self.assertEqual((self.vault.root/'retained16'/r['retention']['id']).read_bytes(),EICAR)
    def test_restore_copy_keeps_retained(self):
        r=evaluate(EICAR,self.vault,scanner=Scanner()); item=r['retention']['id']
        restored=self.vault.restore_copy(item)
        self.assertEqual(Path(restored['path']).read_bytes(),EICAR)
        self.assertTrue((self.vault.root/'retained16'/item).exists())
        self.assertFalse(restored['executed'])
    def test_control_never_retained(self):
        r=evaluate(CONTROL,self.vault,scanner=Scanner('no_match',''))
        self.assertEqual(r['decision'],'no_match_no_clearance');self.assertIsNone(r['safe'])
        self.assertEqual(self.vault.inventory(),[])
    def test_static_signal_not_quarantined(self):
        r=evaluate(b'send me your password',self.vault,scanner=Scanner('no_match',''))
        self.assertEqual(r['decision'],'retain_review');self.assertTrue(r['signal_codes'])
        self.assertEqual(self.vault.inventory(),[])
    def test_heuristics_not_retained(self):
        r=evaluate(CONTROL,self.vault,scanner=Scanner('inconclusive','Heuristics.Encrypted'))
        self.assertEqual(r['decision'],'retain_review');self.assertEqual(self.vault.inventory(),[])
    def test_matched_heuristics_rejected(self):
        r=evaluate(CONTROL,self.vault,scanner=Scanner('matched','Heuristics.Limits.Exceeded'))
        self.assertEqual(r['decision'],'retain_review')
    def test_error_not_clean(self):
        self.assertEqual(evaluate(CONTROL,self.vault,scanner=Scanner('error',''))['decision'],'retain_review')
    def test_unavailable_not_clean(self):
        self.assertEqual(evaluate(CONTROL,self.vault,scanner=Scanner('unavailable','',version=''))['decision'],'retain_review')
    def test_hash_mismatch_not_retained(self):
        self.assertEqual(evaluate(EICAR,self.vault,scanner=Scanner(bad_hash=True))['decision'],'retain_review')
    def test_missing_version_not_retained(self):
        self.assertEqual(evaluate(EICAR,self.vault,scanner=Scanner(version=''))['decision'],'retain_review')
    def test_empty_signature_not_retained(self):
        self.assertEqual(evaluate(EICAR,self.vault,scanner=Scanner(signature=''))['decision'],'retain_review')
    def test_unknown_status_not_clean(self):
        self.assertEqual(evaluate(CONTROL,self.vault,scanner=Scanner('safe',''))['decision'],'retain_review')
    def test_no_match_with_signature_rejected(self):
        self.assertEqual(evaluate(CONTROL,self.vault,scanner=Scanner('no_match','unexpected'))['decision'],'retain_review')
    def test_no_automatic_policy(self):
        r=evaluate(EICAR,self.vault,scanner=Scanner())
        for key in ('samples_executed','original_removed','trust_auto_added','active_rules_changed','zero_day_confirmed'):
            self.assertFalse(r[key])
    def test_original_preserved(self):
        p=self.root/'original';p.write_bytes(EICAR)
        evaluate(p.read_bytes(),self.vault,scanner=Scanner())
        self.assertEqual(p.read_bytes(),EICAR)
    def test_modified_copy_rejected(self):
        item=self.vault.retain(EICAR,'EICAR')['id'];(self.vault.root/'retained16'/item).write_bytes(CONTROL)
        with self.assertRaises(ValueError):self.vault.restore_copy(item)
    def test_symlink_copy_rejected(self):
        item=self.vault.retain(EICAR,'EICAR')['id'];p=self.vault.root/'retained16'/item
        p.unlink();p.symlink_to('/etc/passwd')
        with self.assertRaises(ValueError):self.vault.restore_copy(item)
    def test_hardlink_copy_rejected(self):
        item=self.vault.retain(EICAR,'EICAR')['id'];os.link(self.vault.root/'retained16'/item,self.root/'link')
        with self.assertRaises(ValueError):self.vault.restore_copy(item)
    def test_executable_copy_rejected(self):
        item=self.vault.retain(EICAR,'EICAR')['id'];(self.vault.root/'retained16'/item).chmod(0o700)
        with self.assertRaises(ValueError):self.vault.restore_copy(item)
    def test_existing_destination_preserved(self):
        item=self.vault.retain(EICAR,'EICAR')['id'];p=self.vault.root/'restored16'/item;p.write_bytes(CONTROL)
        with self.assertRaises(FileExistsError):self.vault.restore_copy(item)
        self.assertEqual(p.read_bytes(),CONTROL)
    def test_invalid_restore_id(self):
        for item in ('../file','',None,'0'*32):
            with self.assertRaises(ValueError):self.vault.restore_copy(item)
    def test_restore_twice_rejected(self):
        item=self.vault.retain(EICAR,'EICAR')['id'];self.vault.restore_copy(item)
        with self.assertRaises(ValueError):self.vault.restore_copy(item)
    def test_prepared_record_preserved_on_io_failure(self):
        with patch('immune_local.av_retention.write_new',side_effect=OSError('simulado')):
            with self.assertRaises(OSError):self.vault.retain(EICAR,'EICAR')
        self.assertEqual(self.vault.inventory()[0]['status'],'prepared')
    def test_capacity_no_autodelete(self):
        for i in range(100):self.vault.retain(b'benign', 'Test.Fixture')
        with self.assertRaises(ValueError):self.vault.retain(b'benign','Test.Fixture')
        self.assertEqual(len(self.vault.inventory()),100)
    def test_input_limits(self):
        for data in ('text',b'x'*(1048576+1)):
            with self.assertRaises(ValueError):evaluate(data,self.vault,scanner=Scanner())
    def test_kind_rejected(self):
        with self.assertRaises(ValueError):evaluate(CONTROL,self.vault,scanner=Scanner(),kind='exec')
    def test_signature_validation(self):
        for value in ('','<script>', 'Heuristics.Bad',None):self.assertFalse(valid_signature(value))
    def test_private_modes(self):
        item=self.vault.retain(EICAR,'EICAR')['id']
        self.assertEqual((self.vault.root/'retained16'/item).stat().st_mode&0o777,0o600)
    def test_parent_symlink_rejected(self):
        p=self.root/'alias';p.symlink_to(self.root/'state',target_is_directory=True)
        with self.assertRaises(ValueError):RetentionVault(p/'new')
    def test_shared_root_rejected(self):
        p=self.root/'shared';p.mkdir(mode=0o755)
        with self.assertRaises(ValueError):RetentionVault(p)
    def test_demo_double_passes_restoration(self):
        class Fixed:
            def scan(self,data):return Scanner('matched' if data==EICAR else 'no_match','EICAR' if data==EICAR else '').scan(data)
        r=run_demo(self.root,Fixed());self.assertEqual(r['status'],'passed_fixed_fixtures')
        self.assertEqual(r['measurement'],'test_double');self.assertTrue(r['originals_preserved'])
    def test_demo_missing_engine_blocked(self):
        r=run_demo(self.root,Scanner('unavailable','',version=''))
        self.assertEqual(r['status'],'blocked');self.assertEqual(r['inventory'],[])
    def test_report_escapes_content(self):
        r=render({'signature':'<script>alert(1)</script>'})
        self.assertNotIn('<script>',r);self.assertIn('default-src',r)

if __name__=='__main__':unittest.main()
