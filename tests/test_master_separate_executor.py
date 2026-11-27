"""Separación broker/ejecutor con dobles; no instalar ni ejecutar malware."""
import hashlib,importlib.util,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from immune_local.service_executor import Executor,RemoteFixedSandbox
from immune_local.service_broker import Broker,FIXTURES,SandboxUnavailable
from immune_local.active_flow import digest

class Runner:
    def __init__(self):self.calls=[];self.last={'fixture_check_passed':True}
    def __call__(self,data):self.calls.append(data)

class ExecutorTests(unittest.TestCase):
    def setUp(self):self.runner=Runner();self.worker=Executor(997,runner=self.runner,probe={'available':True})
    def req(self,**kwargs):return self.worker.handle(kwargs,997)
    def test_operator_uid_rejected(self):
        with self.assertRaises(PermissionError):self.worker.handle({'command':'status'},1000)
    def test_unknown_uid_before_parse(self):
        with self.assertRaises(PermissionError):self.worker.handle(None,1000)
    def test_arbitrary_case_rejected(self):
        with self.assertRaises(ValueError):self.req(command='execute',case='user.py',sha256='x')
    def test_extra_payload_rejected(self):
        with self.assertRaises(ValueError):self.req(command='execute',case='control',sha256=digest(FIXTURES['control']),payload='code')
    def test_hash_rejected(self):
        with self.assertRaises(ValueError):self.req(command='execute',case='control',sha256='wrong')
        self.assertEqual(self.runner.calls,[])
    def test_fixed_bytes_only(self):
        self.req(command='execute',case='control',sha256=digest(FIXTURES['control']));self.assertEqual(self.runner.calls,[FIXTURES['control']])
    def test_unavailable_blocks(self):
        self.worker.probe={'available':False}
        with self.assertRaises(SandboxUnavailable):self.req(command='execute',case='control',sha256=digest(FIXTURES['control']))
    def test_remote_never_transmits_payload(self):
        calls=[]
        def requester(req):calls.append(req);return {'executor_uid':998,'observation':{'fixture_check_passed':True}}
        runner=RemoteFixedSandbox(requester);runner(FIXTURES['control']);self.assertEqual(set(calls[0]),{'command','case','sha256'})
    def test_remote_failure_blocks(self):
        runner=RemoteFixedSandbox(lambda req:{'executor_uid':998,'observation':{'fixture_check_passed':False}})
        with self.assertRaises(SandboxUnavailable):runner(FIXTURES['control'])
    def test_remote_arbitrary_bytes_blocked(self):
        calls=[]
        with self.assertRaises(ValueError):RemoteFixedSandbox(calls.append)(b'unknown')
        self.assertEqual(calls,[])

class ProbeTests(unittest.TestCase):
    def test_recovery_refreshes_readiness(self):
        with tempfile.TemporaryDirectory() as d:
            state={'available':False};broker=Broker(Path(d)/'state',1000,runner=lambda data:None,probe_provider=lambda:dict(state))
            try:
                self.assertFalse(broker.handle({'command':'status'},1000)['sandbox_probe']['available'])
                state['available']=True;self.assertTrue(broker.handle({'command':'status'},1000)['sandbox_probe']['available'])
            finally:broker.close()
    def test_dead_executor_blocks(self):
        with tempfile.TemporaryDirectory() as d:
            def broken():raise OSError('double')
            broker=Broker(Path(d)/'state',1000,runner=lambda data:None,probe_provider=broken)
            try:self.assertFalse(broker.handle({'command':'status'},1000)['sandbox_probe']['available'])
            finally:broker.close()
    def test_broker_unit_keeps_masks(self):
        root=Path(__file__).resolve().parents[1]
        text=(root/'deploy/immune-lab32.service').read_text()
        self.assertIn('ProtectKernelTunables=yes',text);self.assertIn('ProtectKernelLogs=yes',text)
        worker=(root/'deploy/immune-exec32.service').read_text();self.assertIn('User=immune32exec',worker)
        self.assertIn('InaccessiblePaths=/var/lib/immune-lab32 /etc/immune-lab32',worker)

spec=importlib.util.spec_from_file_location('update32',Path(__file__).resolve().parents[1]/'scripts/update_service32.py')
updater=importlib.util.module_from_spec(spec);spec.loader.exec_module(updater)
class UpdateTests(unittest.TestCase):
    def test_previous_changed_refused(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'file.py').write_bytes(b'changed')
            with self.assertRaises(ValueError):updater.validate_previous({'file.py':hashlib.sha256(b'old').hexdigest()},root,root/'unit',False)
    def test_previous_exact_accepted(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'file.py').write_bytes(b'old');updater.validate_previous({'file.py':hashlib.sha256(b'old').hexdigest()},root,root/'unit',False)
    def test_update_plan_no_commands(self):
        with patch('sys.argv',['update']),patch.object(updater.subprocess,'run') as run:self.assertEqual(updater.main(),0);run.assert_not_called()
if __name__=='__main__':unittest.main()
