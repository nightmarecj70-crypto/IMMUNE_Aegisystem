"""Protocolo real local, credenciales del kernel y sandbox con dobles benignos."""
import errno,json,os,socket,stat,struct,tempfile,unittest
from types import SimpleNamespace
from unittest.mock import MagicMock,patch
from pathlib import Path
from immune_local.service_broker import Broker,FixedSandbox,FIXTURES,SandboxUnavailable,peer_uid,receive,send,serve_connection,call,prepare_socket

class BrokerTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.calls=[]
        self.broker=Broker(Path(self.temp.name)/'state',1000,runner=self.calls.append,probe={'available':True})
    def tearDown(self):self.broker.close();self.temp.cleanup()
    def req(self,**args):return self.broker.handle(args,1000)
    def item(self):return self.req(command='submit',case='control')
    def approve(self,item):return self.req(command='approve',id=item['id'],sha256=item['sha'],acknowledge_risk=True)
    def test_unauthorized_before_parsing(self):
        with self.assertRaises(PermissionError):self.broker.handle(None,2000)
    def test_status_scope(self):self.assertFalse(self.req(command='status')['arbitrary_code_accepted'])
    def test_arbitrary_case_rejected(self):
        with self.assertRaises(ValueError):self.req(command='submit',case='user.py')
    def test_command_rejected(self):
        with self.assertRaises(ValueError):self.req(command='shell')
    def test_extra_fields_rejected(self):
        with self.assertRaises(ValueError):self.req(command='status',uid=1000)
    def test_missing_fields_rejected(self):
        with self.assertRaises(ValueError):self.req(command='submit')
    def test_bad_id(self):
        with self.assertRaises(ValueError):self.req(command='dispatch',id='../file')
    def test_no_approval_no_execution(self):
        i=self.item();self.assertFalse(self.req(command='dispatch',id=i['id'])['runner_called']);self.assertEqual(self.calls,[])
    def test_approved_once(self):
        i=self.item();self.approve(i);self.req(command='dispatch',id=i['id']);self.req(command='dispatch',id=i['id']);self.assertEqual(self.calls,[FIXTURES['control']])
    def test_revoke(self):
        i=self.item();self.approve(i);self.req(command='revoke',id=i['id']);self.assertFalse(self.req(command='dispatch',id=i['id'])['runner_called'])
    def test_recover_not_release(self):
        i=self.item();r=self.req(command='recover_check',id=i['id']);self.assertEqual(r['state'],'held');self.assertFalse(r['executed'])
    def test_unavailable_blocks_approval(self):
        i=self.item();self.broker.probe={'available':False}
        with self.assertRaises(SandboxUnavailable):self.approve(i)
    def test_probe_loss_blocks_execution(self):
        i=self.item();self.approve(i);self.broker.probe={'available':False}
        with self.assertRaises(SandboxUnavailable):self.req(command='dispatch',id=i['id'])
        self.assertEqual(self.calls,[])
    def test_wrong_hash(self):
        i=self.item()
        with self.assertRaises(ValueError):self.req(command='approve',id=i['id'],sha256='wrong',acknowledge_risk=True)
    def test_consent_exact_boolean(self):
        i=self.item()
        with self.assertRaises(ValueError):self.req(command='approve',id=i['id'],sha256=i['sha'],acknowledge_risk=1)

class ProtocolTests(unittest.TestCase):
    def setUp(self):self.a,self.b=socket.socketpair()
    def tearDown(self):self.a.close();self.b.close()
    def test_kernel_peer_uid(self):self.assertEqual(peer_uid(self.a),os.getuid())
    def test_frame_roundtrip(self):send(self.a,{'command':'status'});self.assertEqual(receive(self.b),{'command':'status'})
    def test_zero_frame(self):
        self.a.sendall(struct.pack('!I',0))
        with self.assertRaises(ValueError):receive(self.b)
    def test_oversize_before_payload(self):
        self.a.sendall(struct.pack('!I',513))
        with self.assertRaises(ValueError):receive(self.b)
    def test_duplicate_keys(self):
        raw=b'{"command":"status","command":"submit"}';self.a.sendall(struct.pack('!I',len(raw))+raw)
        with self.assertRaises(ValueError):receive(self.b)
    def test_invalid_utf8(self):
        self.a.sendall(struct.pack('!I',1)+b'\xff')
        with self.assertRaises(ValueError):receive(self.b)
    def test_truncated_frame(self):
        self.a.sendall(struct.pack('!I',20)+b'{}');self.a.shutdown(socket.SHUT_WR)
        with self.assertRaises(ValueError):receive(self.b)
    def test_send_limit(self):
        with self.assertRaises(ValueError):send(self.a,{'x':'y'*600},maximum=512)
    def test_unauthorized_real_connection(self):
        class Dummy:
            operator_uid=os.getuid()+1
            def handle(self,*args):raise AssertionError('No debe leer ni despachar')
        serve_connection(self.b,Dummy());self.assertFalse(receive(self.a)['ok'])

class SandboxTests(unittest.TestCase):
    def test_arbitrary_bytes_rejected(self):
        calls=[];runner=FixedSandbox(lambda *a,**k:calls.append(a))
        with self.assertRaises(ValueError):runner(b'unknown')
        self.assertEqual(calls,[])
    def test_unavailable_never_success(self):
        runner=FixedSandbox(lambda *a,**k:{'status':'unavailable','reason':'double'})
        with self.assertRaises(SandboxUnavailable):runner(FIXTURES['control'])
    def test_stdout_claim_not_evidence(self):
        runner=FixedSandbox(lambda *a,**k:{'status':'completed_unclassified','untrusted_sample_stdout':'safe','observation_completed':False})
        with self.assertRaises(SandboxUnavailable):runner(FIXTURES['control'])
    def test_external_control_and_snapshot(self):
        def executor(path,sha,**kwargs):
            self.assertEqual(path.read_bytes(),FIXTURES['control']);self.assertTrue(kwargs['authorized'])
            return {'status':'completed_unclassified','observation_completed':True,'trace':{'events':[{'operation':'write_open_attempt','target_role':'scratch','return_value':3}]},'launcher_policy_verified':True,'decoy_unchanged':True,'snapshot_unchanged':True}
        runner=FixedSandbox(executor);runner(FIXTURES['control']);self.assertTrue(runner.last['fixture_check_passed'])
    def test_missing_policy_blocks(self):
        def executor(*args,**kwargs):return {'status':'completed_unclassified','observation_completed':True,'trace':{'events':[{'operation':'write_open_attempt','target_role':'scratch','return_value':3}]}}
        with self.assertRaises(SandboxUnavailable):FixedSandbox(executor)(FIXTURES['control'])
    def test_denied_write_event(self):
        def executor(*args,**kwargs):return {'status':'completed_unclassified','launcher_policy_verified':True,'decoy_unchanged':True,'snapshot_unchanged':True,'observation_completed':True,'trace':{'events':[{'operation':'write_open_attempt','target_role':'protected_decoy','return_value':-1,'errno':'EROFS'}]}}
        runner=FixedSandbox(executor);runner(FIXTURES['write_denied']);self.assertTrue(runner.last['fixture_check_passed'])

class SocketRecoveryTests(unittest.TestCase):
    def test_regular_file_preserved(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'socket';path.write_text('benign')
            with self.assertRaises(ValueError):prepare_socket(path)
            self.assertEqual(path.read_text(),'benign')
    def path_double(self):
        path=MagicMock();path.is_symlink.return_value=False;path.exists.return_value=True
        path.lstat.return_value=SimpleNamespace(st_mode=stat.S_IFSOCK,st_uid=os.getuid(),st_dev=1,st_ino=2)
        return path
    def test_active_socket_refused_with_double(self):
        path=self.path_double()
        with patch('immune_local.service_broker.socket.socket') as factory:
            factory.return_value.__enter__.return_value.connect_ex.return_value=0
            with self.assertRaises(ValueError):prepare_socket(path)
        path.unlink.assert_not_called()
    def test_abandoned_socket_recovered_with_double(self):
        path=self.path_double()
        with patch('immune_local.service_broker.socket.socket') as factory:
            factory.return_value.__enter__.return_value.connect_ex.return_value=errno.ECONNREFUSED
            prepare_socket(path)
        path.unlink.assert_called_once()

if __name__=='__main__':unittest.main()
