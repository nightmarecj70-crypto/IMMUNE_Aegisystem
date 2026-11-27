"""Dobles ARM verifican puertas, no hardware. Auxiliar real con datos propios."""
import contextlib
import io
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from immune_local.platform37 import Profile, capability_matrix, classify, LinuxPort
import lab_platform37 as lab
X86=Profile('Linux','x86_64',64,'little')
ARM=Profile('Linux','aarch64',64,'little')
GOOD={key:{'status':'passed'} for key in ('ast','private_sqlite','local_socketpair','seccomp_helper')}
class Platform37Tests(unittest.TestCase):
 def test_x86_not_hardware_attestation(self):
  result=capability_matrix(X86);self.assertTrue(result['eligible_linux_profile']);self.assertFalse(result['physical_hardware_authenticated']);self.assertFalse(result['emulation_excluded'])
 def test_arm_profile_not_hardware(self):
  result=capability_matrix(ARM);self.assertTrue(result['eligible_linux_profile']);self.assertFalse(result['arm_hardware_validated'])
 def test_mobile_unsupported(self):
  for profile in (Profile('iOS','aarch64',64,'little'),Profile('Linux','aarch64',64,'little',True)):
   with self.subTest(profile=profile):self.assertFalse(profile.eligible);self.assertEqual(set(capability_matrix(profile)['capabilities'].values()),{'unsupported'})
 def test_wrong_abi_rejected(self):
  for profile in (Profile('Linux','armv7',32,'little'),Profile('Linux','aarch64',64,'big'),Profile('Windows','x86_64',64,'little')):
   with self.subTest(profile=profile):
    self.assertFalse(profile.eligible)
    with self.assertRaises(ValueError):LinuxPort(profile)
 def test_x86_runtime_not_arm(self):self.assertEqual(classify(X86,GOOD),'x86_fixed_checks_passed_arm_pending')
 def test_arm_runtime_still_needs_hardware(self):self.assertEqual(classify(ARM,GOOD),'reported_arm64_fixed_checks_passed_hardware_pending')
 def test_missing_and_failed_checks_block(self):
  for key in GOOD:
   for value in ({'status':'not_run'},{'status':'failed'},None):
    with self.subTest(key=key,value=value):self.assertEqual(classify(X86,dict(GOOD,**{key:value})),'blocked_or_failed')
  self.assertEqual(classify(X86,{}),'blocked_or_failed')
 def test_plan_no_probe(self):
  with patch.object(lab.Profile,'current',return_value=X86),patch.object(lab,'own_probe') as probe:
   self.assertEqual(lab.collect()['status'],'plan_only');probe.assert_not_called()
 def test_unsupported_no_probe(self):
  with patch.object(lab.Profile,'current',return_value=Profile('iOS','aarch64',64,'little')),patch.object(lab,'own_probe') as probe:
   self.assertEqual(lab.collect(True)['status'],'unsupported_platform');probe.assert_not_called()
 def test_root_refused(self):
  with patch.object(lab.Profile,'current',return_value=X86),patch.object(lab.os,'geteuid',return_value=0),patch.object(lab,'own_probe') as probe:
   with self.assertRaises(ValueError):lab.collect(True)
   probe.assert_not_called()
 def test_engine_mismatch_before_probe(self):
  with patch.object(lab.Profile,'current',return_value=X86),patch.object(lab.os,'geteuid',return_value=1000),patch.object(lab,'inspect_binary',return_value={'header_compatible':False}),patch.object(lab,'own_probe') as probe:
   self.assertEqual(lab.collect(True,Path('/fixed-engine'))['status'],'blocked_or_failed');probe.assert_not_called()
 def test_incomplete_helper_blocks(self):
  with patch.object(lab.Profile,'current',return_value=X86),patch.object(lab.os,'geteuid',return_value=1000),patch.object(lab,'own_probe',return_value={}):
   result=lab.collect(True);self.assertEqual(result['status'],'blocked_or_failed');self.assertTrue(result['errors'])
 def probe_report(self,evidence):
  core={key:value for key,value in GOOD.items() if key!='seccomp_helper'}
  with patch.object(lab.Profile,'current',return_value=X86),patch.object(lab.os,'geteuid',return_value=1000),patch.object(lab,'own_probe',side_effect=[core,evidence]):return lab.collect(True)
 def test_filter_failure_blocks(self):self.assertEqual(self.probe_report({'fork_denied':False,'exec_denied':True})['status'],'blocked_or_failed')
 def test_filter_numeric_not_bool(self):self.assertEqual(self.probe_report({'fork_denied':1,'exec_denied':1})['status'],'blocked_or_failed')
 def test_success_keeps_pending_breaches(self):
  report=self.probe_report({'fork_denied':True,'exec_denied':True});self.assertTrue(report['platform_suite_passed'])
  for key in ('commercial_release_ready','full_stack_48h_validated','arm_hardware_validated'):self.assertFalse(report[key])
 def test_timeout_visible(self):
  with patch.object(lab.Profile,'current',return_value=X86),patch.object(lab.os,'geteuid',return_value=1000),patch.object(lab,'own_probe',side_effect=subprocess.TimeoutExpired('fixed',15)):
   report=lab.collect(True);self.assertEqual(report['status'],'blocked_or_failed');self.assertIn('TimeoutExpired',report['errors'][0])
 def test_engines_require_authorization(self):
  with contextlib.redirect_stderr(io.StringIO()):
   with self.assertRaises(SystemExit):lab.main(['--run-engines'])
 def test_real_fixed_worker(self):
  result=lab.own_probe('core');self.assertEqual(set(result),{'ast','private_sqlite','local_socketpair'});self.assertTrue(all(item['status']=='passed' for item in result.values()))
 def test_arbitrary_program_blocked(self):
  with self.assertRaises(KeyError):lab.own_probe('/bin/sh')
 def test_plan_no_output_directory(self):
  with tempfile.TemporaryDirectory() as temp,contextlib.redirect_stdout(io.StringIO()):
   destination=Path(temp)/'not-created';self.assertEqual(lab.main(['--reports',str(destination)]),0);self.assertFalse(destination.exists())
if __name__=='__main__':unittest.main()

class EngineGateTests(unittest.TestCase):
 def common(self):return {key:value for key,value in GOOD.items() if key!='seccomp_helper'}
 def test_cross_arch_config_never_invokes_engines(self):
  import immune_local.slm as slm
  import immune_local.integrated_lab as integrated
  with tempfile.TemporaryDirectory() as temp:
   engine=Path(temp)/'engine';engine.write_text('cabecera ficticia')
   with patch.object(lab.Profile,'current',return_value=X86),patch.object(lab.os,'geteuid',return_value=1000),patch.object(lab,'own_probe',side_effect=[self.common(),{'fork_denied':True,'exec_denied':True}]),patch.object(slm,'load_config',return_value={'llama_cli':str(engine)}),patch.object(lab,'inspect_binary',return_value={'header_compatible':False}),patch.object(integrated,'supervise') as run:
    report=lab.collect(True,config=Path('fixed.json'),run_engines=True,folder=Path(temp))
    self.assertEqual(report['status'],'blocked_or_failed');run.assert_not_called()
 def test_failed_engine_suite_never_overrides_core_checks(self):
  import immune_local.slm as slm
  import immune_local.integrated_lab as integrated
  with tempfile.TemporaryDirectory() as temp:
   engine=Path(temp)/'engine';engine.write_text('cabecera ficticia')
   result={'status':'failed','components':{'clamav':{'status':'failed'},'slm':{'status':'not_run'},'sandbox':{'status':'passed'},'static':{'status':'passed'}}}
   with patch.object(lab.Profile,'current',return_value=X86),patch.object(lab.os,'geteuid',return_value=1000),patch.object(lab,'own_probe',side_effect=[self.common(),{'fork_denied':True,'exec_denied':True}]),patch.object(slm,'load_config',return_value={'llama_cli':str(engine)}),patch.object(lab,'inspect_binary',return_value={'header_compatible':True}),patch.object(integrated,'supervise',return_value=result):
    report=lab.collect(True,config=Path('fixed.json'),run_engines=True,folder=Path(temp))
    self.assertEqual(report['status'],'blocked_or_failed');self.assertFalse(report['slm_run']);self.assertFalse(report['commercial_release_ready'])
 def test_engine_suite_pass_still_not_hardware_or_commercial(self):
  import immune_local.slm as slm
  import immune_local.integrated_lab as integrated
  with tempfile.TemporaryDirectory() as temp:
   engine=Path(temp)/'engine';engine.write_text('cabecera ficticia')
   result={'status':'completed_requested_fixtures','components':{key:{'status':'passed'} for key in ('clamav','slm','sandbox','static')}}
   result['components']['slm']['result']={'status':'candidate'}
   with patch.object(lab.Profile,'current',return_value=ARM),patch.object(lab.os,'geteuid',return_value=1000),patch.object(lab,'own_probe',side_effect=[self.common(),{'fork_denied':True,'exec_denied':True}]),patch.object(slm,'load_config',return_value={'llama_cli':str(engine)}),patch.object(lab,'inspect_binary',return_value={'header_compatible':True}),patch.object(integrated,'supervise',return_value=result):
    report=lab.collect(True,config=Path('fixed.json'),run_engines=True,folder=Path(temp))
    self.assertEqual(report['native_engines']['status'],'completed_requested_fixtures');self.assertFalse(report['arm_hardware_validated']);self.assertFalse(report['commercial_release_ready'])
