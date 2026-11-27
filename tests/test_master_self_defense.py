"""Archivos y auxiliares ficticios propios; nunca tocar procesos ajenos."""
import copy
import ctypes
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock,patch

from immune_local.self_defense_audit import open_lock,compare_memory,service_template_audit,apply_guard,run_lab,read_line,memory_open_probe
from lab_self_defense import render

UNIT=Path(__file__).parent.parent/'deploy/immune-local.service'


class LockTests(unittest.TestCase):
    def setUp(self):self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
    def tearDown(self):self.temp.cleanup()
    def test_lock_private_mode(self):
        root=self.root/'state';fd=open_lock(root)
        try:self.assertEqual((root/'guard20.lock').stat().st_mode&0o777,0o600)
        finally:os.close(fd)
    def test_second_lock_refused(self):
        fd=open_lock(self.root)
        try:
            with self.assertRaises(BlockingIOError):open_lock(self.root)
        finally:os.close(fd)
    def test_lock_released_on_close(self):
        fd=open_lock(self.root);os.close(fd);other=open_lock(self.root);os.close(other)
    def test_shared_state_rejected(self):
        self.root.chmod(0o755)
        with self.assertRaises(ValueError):open_lock(self.root)
    def test_symlink_state_rejected(self):
        p=self.root/'link';p.symlink_to(self.root,target_is_directory=True)
        with self.assertRaises(ValueError):open_lock(p)
    def test_parent_symlink_rejected(self):
        p=self.root/'link';p.symlink_to(self.root,target_is_directory=True)
        with self.assertRaises(ValueError):open_lock(p/'child')
    def test_symlink_lock_rejected(self):
        p=self.root/'guard20.lock';p.symlink_to('/etc/passwd')
        with self.assertRaises(OSError):open_lock(self.root)
    def test_hardlink_lock_rejected(self):
        p=self.root/'guard20.lock';p.write_bytes(b'benign');p.chmod(0o600);os.link(p,self.root/'alias')
        with self.assertRaises(ValueError):open_lock(self.root)
    def test_shared_lock_rejected(self):
        p=self.root/'guard20.lock';p.write_bytes(b'benign');p.chmod(0o666)
        with self.assertRaises(ValueError):open_lock(self.root)
    def test_fifo_lock_nonblocking_rejected(self):
        os.mkfifo(self.root/'guard20.lock',0o600)
        with self.assertRaises(ValueError):open_lock(self.root)


class PolicyTests(unittest.TestCase):
    def test_correct_template_not_runtime_enforcement(self):
        r=service_template_audit(UNIT)
        self.assertTrue(r['template_checks_passed']);self.assertFalse(r['runtime_enforcement_verified'])
        self.assertFalse(r['service_installed_by_this_step'])
    def test_missing_guard_directive_fails(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'service';p.write_text(UNIT.read_text().replace('NoNewPrivileges=yes','NoNewPrivileges=no'))
            self.assertFalse(service_template_audit(p)['template_checks_passed'])
    def test_duplicate_directive_fails(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'service';p.write_text(UNIT.read_text()+'\nNoNewPrivileges=yes\n')
            self.assertFalse(service_template_audit(p)['template_checks_passed'])
    def test_no_dedicated_account_fails(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'service';p.write_text(UNIT.read_text().replace('User=immune-local','User=root'))
            self.assertFalse(service_template_audit(p)['template_checks_passed'])
    def test_unbounded_restart_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'service';p.write_text(UNIT.read_text().replace('StartLimitBurst=3','StartLimitBurst=0'))
            self.assertFalse(service_template_audit(p)['template_checks_passed'])
    def test_memory_positive_control_required(self):
        self.assertEqual(compare_memory({'status':'denied'},{'status':'denied'}),'environment_denied_both_not_attributable_to_guard')
    def test_memory_differential(self):
        self.assertEqual(compare_memory({'status':'opened_readonly'},{'status':'denied'}),'guard_denial_observed_with_positive_control')
    def test_memory_access_gap_not_hidden(self):
        self.assertEqual(compare_memory({'status':'opened_readonly'},{'status':'opened_readonly'}),'hardened_access_not_denied_in_this_environment')
    def test_memory_inconclusive(self):
        self.assertEqual(compare_memory({'status':'inconclusive'},{'status':'inconclusive'}),'inconclusive')
    def test_dead_process_no_memory_open(self):
        process=Mock();process.poll.return_value=0
        with patch('immune_local.self_defense_audit.os.open') as opened:
            self.assertEqual(memory_open_probe(process)['status'],'inconclusive');opened.assert_not_called()
    def test_guard_uses_existing_harden(self):
        good={'no_new_privs':True,'dumpable':0,'core_limits':[0,0]}
        with patch('immune_local.self_defense_audit.harden') as harden,patch('immune_local.self_defense_audit.os.umask'),patch('immune_local.self_defense_audit.resource.getrlimit',return_value=(1024,1024)),patch('immune_local.self_defense_audit.resource.setrlimit') as limit,patch('immune_local.self_defense_audit.current_guard',return_value=good):
            self.assertEqual(apply_guard(),good);harden.assert_called_once();self.assertEqual(limit.call_args.args[1],(128,128))
    def test_failed_kernel_readback_not_ready(self):
        with patch('immune_local.self_defense_audit.harden'),patch('immune_local.self_defense_audit.os.umask'),patch('immune_local.self_defense_audit.resource.getrlimit',return_value=(1024,1024)),patch('immune_local.self_defense_audit.resource.setrlimit'),patch('immune_local.self_defense_audit.current_guard',return_value={'no_new_privs':False,'dumpable':0,'core_limits':[0,0]}):
            with self.assertRaises(ValueError):apply_guard()
    def test_lower_existing_limit_preserved(self):
        with patch('immune_local.self_defense_audit.harden'),patch('immune_local.self_defense_audit.os.umask'),patch('immune_local.self_defense_audit.resource.getrlimit',return_value=(32,32)),patch('immune_local.self_defense_audit.resource.setrlimit') as limit,patch('immune_local.self_defense_audit.current_guard',return_value={'no_new_privs':True,'dumpable':0,'core_limits':[0,0]}):
            apply_guard();self.assertEqual(limit.call_args.args[1],(32,32))
    def test_report_escapes_messages(self):
        self.assertNotIn('<script>',render({'data':'<script>alert(1)</script>'}))


class RealBenignTests(unittest.TestCase):
    def test_actual_owned_helpers_settings_lock_and_stop(self):
        # Prueba real sobre auxiliares ficticios. Ser root en CI no se convierte
        # en una validación de ejecución como usuario normal.
        with tempfile.TemporaryDirectory() as t:r=run_lab(Path(t))
        print(json.dumps({'actual_lab_status':r['status'],'uid':r['guard']['uid'],'memory_comparison':r['memory_comparison'],'same_uid_sigterm_stopped_lab_helper':r['same_uid_sigterm_stopped_lab_helper']}))
        self.assertTrue(r['guard']['no_new_privs']);self.assertEqual(r['guard']['dumpable'],0)
        self.assertEqual(r['guard']['core_limits'],[0,0]);self.assertTrue(r['duplicate_instance_refused'])
        self.assertTrue(r['orderly_stop_verified']);self.assertTrue(r['same_uid_sigterm_stopped_lab_helper'])
        self.assertFalse(r['root_resistant']);self.assertFalse(r['same_uid_signal_resistant'])
        self.assertEqual(r['memory_bytes_read'],0);self.assertEqual(r['memory_bytes_written'],0)
        if os.getuid()==0:self.assertEqual(r['status'],'not_validated')
        else:self.assertEqual(r['status'],'runtime_settings_verified_with_security_gaps')

if __name__=='__main__':unittest.main()
