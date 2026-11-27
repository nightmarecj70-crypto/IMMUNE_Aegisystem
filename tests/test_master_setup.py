"""Preparación sin sudo, perfiles conservados y verificación sin falsos éxitos."""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch,Mock
from immune_local.local_setup import (require_user,safe_directory,prepare_environment,validate_venv,
    accepted_observation,run_setup,write_setup_report,ROOT)
from deploy.system_setup import dependency_commands,trusted_profile,validate_profile_content,activate_profile,require_root,main as admin_main

PROFILE=b'profile bwrap /usr/bin/bwrap { }\nprofile unpriv_bwrap { audit deny capability, }\n'
TOOLS={name:{'path':'/usr/bin/'+name,'available':True} for name in ('bubblewrap','strace','clamav','freshclam')}

def observed(case):
    return {'exit_code':0,'data':{'status':'control_observed' if case=='control' else 'policy_denial_observed',
            'original_intact':True,'scope':'fixed_benign_fixture_only','original_user_sample_executed':False},'diagnostic':''}

class PathTests(unittest.TestCase):
    def test_prepare_requires_normal_user(self):
        with patch('os.geteuid',return_value=0),self.assertRaises(ValueError):require_user()
    def test_admin_requires_root(self):
        with patch('os.geteuid',return_value=1000),self.assertRaises(ValueError):require_root()
    def test_symlink_destination_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            base=Path(temp);(base/'link').symlink_to(base,target_is_directory=True)
            with self.assertRaises(ValueError):safe_directory(base/'link'/'venv')
    def test_existing_file_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/'file';p.write_text('preservar')
            with self.assertRaises(ValueError):safe_directory(p)
            self.assertEqual(p.read_text(),'preservar')
    def test_writable_by_others_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/'directory';p.mkdir();p.chmod(0o777)
            with self.assertRaises(ValueError):safe_directory(p)
    def test_existing_nonvenv_not_erased(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/'venv';p.mkdir();(p/'keep').write_text('datos')
            with self.assertRaises(ValueError):prepare_environment(p)
            self.assertEqual((p/'keep').read_text(),'datos')
    def test_real_venv_created_and_reused(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/'venv';python,created=prepare_environment(p)
            self.assertTrue(created);self.assertTrue(python.is_file())
            _,created_again=prepare_environment(p);self.assertFalse(created_again)
    def test_new_venv_private_under_permissive_umask(self):
        for mask in (0o002,0o000):
            with self.subTest(mask=mask),tempfile.TemporaryDirectory() as temp:
                previous_mask=os.umask(mask)
                try:
                    p=Path(temp)/'venv'
                    _,created=prepare_environment(p)
                    self.assertTrue(created)
                    self.assertEqual(p.stat().st_mode & 0o777,0o700)
                    self.assertEqual((p/'bin').stat().st_mode & 0o777,0o700)
                    self.assertFalse((p/'pyvenv.cfg').stat().st_mode & 0o022)
                    restored_mask=os.umask(mask)
                    self.assertEqual(restored_mask,mask)
                    _,created_again=prepare_environment(p)
                    self.assertFalse(created_again)
                finally:
                    os.umask(previous_mask)
    def test_umask_restored_when_builder_fails(self):
        with tempfile.TemporaryDirectory() as temp:
            previous_mask=os.umask(0o002)
            try:
                with patch('immune_local.local_setup.venv.EnvBuilder.create',side_effect=OSError('fallo simulado')):
                    with self.assertRaises(OSError):prepare_environment(Path(temp)/'venv')
                self.assertEqual(os.umask(0o002),0o002)
            finally:
                os.umask(previous_mask)
    def test_existing_group_writable_directory_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/'venv';p.mkdir();p.chmod(0o775)
            marker=p/'keep';marker.write_text('conservar')
            with self.assertRaises(ValueError):prepare_environment(p)
            self.assertEqual(p.stat().st_mode & 0o777,0o775)
            self.assertEqual(marker.read_text(),'conservar')
    def test_missing_venv_refused(self):
        with tempfile.TemporaryDirectory() as temp,self.assertRaises(ValueError):validate_venv(Path(temp)/'none')
    def test_wrong_interpreter_prefix_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp);(p/'bin').mkdir();(p/'bin/python').write_text('x');(p/'pyvenv.cfg').write_text('x')
            with self.assertRaises(ValueError):validate_venv(p,lambda argv:{'exit_code':0,'data':{'prefix':'/usr','base':'/usr'}})

class SetupTests(unittest.TestCase):
    def mocked(self,action='verify',probe=True,clam=True):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        def runner(argv,**kwargs):
            if argv[-1]=='init':
                Path(argv[argv.index('--state')+1]).mkdir(mode=0o700,parents=True,exist_ok=True)
                return {'exit_code':0,'data':{'self_defense':{'no_new_privs':True,'dumpable':False}}}
            if argv[-1]=='status':return {'exit_code':0,'data':{'sandbox':{'available':probe}}}
            if 'observe-lab' in argv:return observed(argv[argv.index('observe-lab')+1])
            return {'exit_code':0 if clam else 2,'data':None,'diagnostic':'motor'}
        with patch('immune_local.local_setup.require_user'),patch('immune_local.local_setup.validate_venv',return_value=Path('/fake/python')),\
             patch('immune_local.local_setup.prepare_environment',return_value=(Path('/fake/python'),True)),\
             patch('immune_local.local_setup.dependency_report',return_value=copy.deepcopy(TOOLS)):
            return run_setup(action,state_path=Path(temp.name)/'state',runner=runner)
    def test_check_does_not_execute_or_create_venv(self):
        runner=Mock()
        r=run_setup('check',runner=runner);runner.assert_not_called();self.assertFalse(r['runtime_verified'])
    def test_prepare_not_runtime_verified(self):
        r=self.mocked('prepare');self.assertEqual(r['status'],'prepared');self.assertFalse(r['runtime_verified'])
    def test_verified_requires_all_checks(self):
        r=self.mocked();self.assertEqual(r['status'],'verified');self.assertTrue(r['runtime_verified']);self.assertEqual(len(r['checks']),6)
    def test_failed_probe_blocks_and_skips_fixtures(self):
        r=self.mocked(probe=False);self.assertEqual(r['status'],'blocked')
        for check in r['checks']:
            if check['name'] in ('control','write_denied','network_denied'):self.assertIn('reason',check['result'])
    def test_clamav_nonzero_blocks(self):self.assertEqual(self.mocked(clam=False)['status'],'blocked')
    def test_no_system_changes_or_service(self):
        r=self.mocked();self.assertFalse(r['system_modified']);self.assertFalse(r['service_installed']);self.assertFalse(r['slm_run'])
    def test_unexpected_fixture_status_rejected(self):
        result=observed('control');result['data']['status']='clean';self.assertFalse(accepted_observation('control',result))
    def test_changed_original_rejected(self):
        result=observed('control');result['data']['original_intact']=False;self.assertFalse(accepted_observation('control',result))
    def test_missing_sample_execution_flag_rejected(self):
        result=observed('control');del result['data']['original_user_sample_executed'];self.assertFalse(accepted_observation('control',result))
    def test_inconclusive_cli_exit_rejected(self):
        result=observed('control');result['exit_code']=2;self.assertFalse(accepted_observation('control',result))
    def test_root_verify_blocked(self):
        with patch('os.geteuid',return_value=0):r=run_setup('verify')
        self.assertEqual(r['status'],'blocked');self.assertTrue(r['errors'])
    def test_reports_preserve_json_and_escape_html(self):
        r=self.mocked();r['errors']=['<script>test</script>']
        with tempfile.TemporaryDirectory() as temp:
            folder=write_setup_report(r,temp)
            self.assertEqual(json.loads((folder/'report.json').read_text()),r)
            self.assertNotIn('<script>',(folder/'report.html').read_text())
    def test_runtime_evidence_not_reused_across_runs(self):
        r=self.mocked();r['errors']=[]
        with tempfile.TemporaryDirectory() as temp:
            self.assertNotEqual(write_setup_report(r,temp),write_setup_report(r,temp))

class AdminTests(unittest.TestCase):
    def profile_paths(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        base=Path(temp.name);source=base/'source';source.write_bytes(PROFILE);target=base/'target'
        return source,target
    def test_fixed_dependency_commands(self):
        commands=dependency_commands();self.assertEqual(commands[0],['/usr/bin/apt-get','update'])
        self.assertIn('clamav',commands[1]);self.assertNotIn('curl',commands[1])
    def test_plan_never_runs_system_commands(self):
        with patch('deploy.system_setup.execute') as runner,patch('builtins.print'):
            self.assertEqual(admin_main(['plan']),0);runner.assert_not_called()
    def test_admin_without_sudo_does_not_run(self):
        with patch('os.geteuid',return_value=1000),patch('deploy.system_setup.execute') as runner,patch('builtins.print'):
            self.assertEqual(admin_main(['install-deps']),1);runner.assert_not_called()
    def test_bad_profile_not_accepted(self):
        for raw in (b'profile unsafe flags=(unconfined) {}',
                    PROFILE.replace(b'/usr/bin/bwrap {',b'/usr/bin/bwrap flags=( unconfined ) {')):
            with self.subTest(raw=raw),self.assertRaises(ValueError):validate_profile_content(raw)
    def test_profile_content_requires_child_capability_denial(self):
        with self.assertRaises(ValueError):validate_profile_content(PROFILE.replace(b'audit deny capability',b'allow capability'))
    def test_profile_content_recognized(self):validate_profile_content(PROFILE)
    def test_profile_symlink_refused(self):
        source,target=self.profile_paths();target.symlink_to(source)
        with self.assertRaises(ValueError):trusted_profile(target)
    def test_disabled_profile_not_reenabled(self):
        source,target=self.profile_paths();(target.parent/'disable').mkdir();(target.parent/'disable'/target.name).touch()
        with self.assertRaises(ValueError):activate_profile(source,target,runner=Mock())
    def test_existing_profile_preserved(self):
        source,target=self.profile_paths();target.write_bytes(PROFILE+b'# personal\n');before=target.read_bytes()
        # Solo simular la validación administrativa; los temporales tienen otro propietario en usuarios normales.
        with patch('deploy.system_setup.trusted_profile',return_value=before):
            result=activate_profile(source,target,runner=Mock())
        self.assertEqual(target.read_bytes(),before);self.assertFalse(result['created'])
    def test_new_profile_copied_exclusively_after_syntax_check(self):
        source,target=self.profile_paths();runner=Mock()
        metadata=Mock(st_mode=0o40755,st_uid=0)
        with patch('deploy.system_setup.trusted_profile',return_value=PROFILE),patch('pathlib.Path.lstat',return_value=metadata):
            result=activate_profile(source,target,runner=runner)
        self.assertTrue(result['created']);self.assertEqual(target.read_bytes(),PROFILE)
        self.assertEqual(runner.call_args_list[0].args[0][1],'--skip-kernel-load')
        self.assertEqual(runner.call_args_list[1].args[0][1],'--replace')
    def test_invalid_existing_profile_never_replaced(self):
        source,target=self.profile_paths();target.write_bytes(b'custom');runner=Mock()
        with patch('deploy.system_setup.trusted_profile',side_effect=ValueError('manual')),self.assertRaises(ValueError):
            activate_profile(source,target,runner=runner)
        self.assertEqual(target.read_bytes(),b'custom');runner.assert_not_called()
    def test_invalid_syntax_no_target_created(self):
        source,target=self.profile_paths()
        with patch('deploy.system_setup.trusted_profile',return_value=PROFILE),self.assertRaises(RuntimeError):
            activate_profile(source,target,runner=Mock(side_effect=RuntimeError('syntax')))
        self.assertFalse(target.exists())

if __name__=='__main__':unittest.main()
