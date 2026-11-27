"""Regresiones de seguridad con archivos ficticios; no ejecutan malware."""
import base64
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
from immune_local.storage import Store, digest, host_key, read_bounded
from immune_local.engine import evaluate
from immune_local.filters import inspect
from immune_local.clamav import ScanResult, ClamAVScanner
from immune_local.quarantine import quarantine, restore, purge
from immune_local.runtime import bounded_run, sandbox_probe, sandbox_argv
from immune_local.slm import analyze

class Scanner:
    def __init__(self,status):self.status=status
    def scan(self,data):return ScanResult(self.status,digest(data),signature='Benign-Test' if self.status=='matched' else '')

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.store=Store(Path(self.temp.name)/'state')
    def tearDown(self):
        self.store.close();self.temp.cleanup()
    def test_trust_exact_origin_not_subdomains(self):
        self.store.trust('https://pinterest.com/path')
        self.assertTrue(self.store.trusted('https://pinterest.com/other'))
        self.assertIsNone(self.store.trusted('https://evil.pinterest.com/'))
        self.assertIsNone(self.store.trusted('http://pinterest.com/'))
    def test_expired_trust(self):
        with patch('immune_local.storage.time.time',return_value=100):self.store.trust('https://pinterest.com',1)
        self.assertIsNone(self.store.trusted('https://pinterest.com'))
    def test_cache_does_not_hide_password_signal(self):
        self.store.trust('https://pinterest.com')
        report=evaluate(self.store,'envíame tu contraseña'.encode(),'html','https://pinterest.com')
        self.assertEqual(report['decision'],'review')
        self.assertFalse(report['repeat_prompt_suppressed'])
    def test_changed_content_revokes_suppression(self):
        self.store.trust('https://pinterest.com',fingerprint=digest(b'old'))
        report=evaluate(self.store,b'new','html','https://pinterest.com')
        self.assertIn('approved_content_changed',report['signal_codes'])
        self.assertFalse(report['repeat_prompt_suppressed'])
    def test_known_hash_skips_slm(self):
        self.store.signature(digest(b'test'),'operator benign fixture')
        report=evaluate(self.store,b'test',deep=True)
        self.assertEqual(report['decision'],'hash_match');self.assertNotIn('job_id',report)
    def test_unknown_queues_without_running_model(self):
        report=evaluate(self.store,b'unknown',deep=True)
        self.assertEqual(report['deep_status'],'queued')
        self.assertEqual(self.store.db.execute('SELECT status FROM jobs').fetchone()[0],'queued')
    def test_dom_cross_origin_form(self):
        report=inspect(b'<form action="http://other.invalid"><input type="password"></form>','html','https://site.invalid')
        self.assertIn('password_cross_origin',report['signal_codes'])
        self.assertIn('password_over_plaintext_or_non_http',report['signal_codes'])
    def test_legitimate_form_remains_unknown(self):
        report=inspect(b'<form action="/login"><input type="password"></form>','html','https://site.invalid')
        self.assertEqual(report['decision'],'unknown')
    def test_python_is_analyzed_not_executed(self):
        report=inspect(b'eval(user_input)','code')
        self.assertIn('dynamic_code_execution',report['signal_codes'])
        self.assertFalse(report['zero_day_confirmed'])
    def test_symlink_file_rejected(self):
        source=Path(self.temp.name)/'real';source.write_bytes(b'x')
        link=Path(self.temp.name)/'link';link.symlink_to(source)
        with self.assertRaises(OSError):read_bounded(link)
    def test_oversize_file_rejected(self):
        source=Path(self.temp.name)/'big';source.write_bytes(b'x'*(1024*1024+1))
        with self.assertRaises(ValueError):read_bounded(source)
    def test_untrusted_database_symlink_rejected(self):
        root=Path(self.temp.name)/'bad';root.mkdir(mode=0o700)
        (root/'immunesec.db').symlink_to(self.store.path)
        with self.assertRaises(ValueError):Store(root)
    def test_queue_deduplicates_and_claims_once(self):
        first=self.store.enqueue(b'x')
        self.assertEqual(first,self.store.enqueue(b'x'))
        self.assertEqual(self.store.claim()['id'],first)
        self.assertIsNone(self.store.claim())
    def test_candidate_stays_pending_not_active(self):
        self.store.enqueue(b'code');job=self.store.claim()
        self.store.finish(job,{'status':'candidate','review':'hypothesis'})
        self.assertEqual(self.store.db.execute('SELECT status FROM hypotheses').fetchone()[0],'pending_review')
        self.assertEqual(self.store.db.execute('SELECT count(*) FROM signatures').fetchone()[0],0)
        self.assertIsNone(self.store.db.execute('SELECT text FROM jobs').fetchone()[0])
    def test_quarantine_restore_exact_bytes(self):
        source=self.store.root/'inbox'/'test.txt';source.write_bytes(b'benign data')
        result=quarantine(self.store,'test.txt',Scanner('matched'))
        self.assertFalse(source.exists())
        self.assertEqual(result['status'],'quarantined')
        restore(self.store,result['id'])
        self.assertEqual(source.read_bytes(),b'benign data')
    def test_no_match_returns_original(self):
        source=self.store.root/'inbox'/'test.txt';source.write_bytes(b'control')
        result=quarantine(self.store,'test.txt',Scanner('no_match'))
        self.assertEqual(result['status'],'restored');self.assertEqual(source.read_bytes(),b'control')
    def test_failed_scan_retains_and_cannot_purge(self):
        source=self.store.root/'inbox'/'test.txt';source.write_bytes(b'control')
        result=quarantine(self.store,'test.txt',Scanner('error'))
        self.assertEqual(result['status'],'held_review')
        with self.assertRaises(ValueError):purge(self.store,result['id'],result['id'])
        restore(self.store,result['id'])
        self.assertEqual(source.read_bytes(),b'control')
    def test_restore_never_overwrites(self):
        source=self.store.root/'inbox'/'test.txt';source.write_bytes(b'first')
        result=quarantine(self.store,'test.txt',Scanner('matched'))
        source.write_bytes(b'new document')
        with self.assertRaises(FileExistsError):restore(self.store,result['id'])
        self.assertEqual(source.read_bytes(),b'new document')
    def test_purge_requires_confirmation_and_same_hash(self):
        source=self.store.root/'inbox'/'test.txt';source.write_bytes(b'benign')
        result=quarantine(self.store,'test.txt',Scanner('matched'))
        with self.assertRaises(ValueError):purge(self.store,result['id'],'no')
        self.assertEqual(purge(self.store,result['id'],result['id'])['status'],'purged')
    def test_path_traversal_rejected(self):
        with self.assertRaises(ValueError):quarantine(self.store,'../outside')
    def test_modified_quarantine_cannot_restore_or_purge(self):
        source=self.store.root/'inbox'/'test.txt';source.write_bytes(b'benign')
        result=quarantine(self.store,'test.txt',Scanner('matched'))
        (self.store.root/'quarantine'/result['id']).write_bytes(b'changed')
        with self.assertRaises(ValueError):restore(self.store,result['id'])
        with self.assertRaises(ValueError):purge(self.store,result['id'],result['id'])
    def test_antivirus_failure_overrides_trust_suppression(self):
        self.store.trust('https://site.invalid')
        result=evaluate(self.store,b'control','html','https://site.invalid',clamav=True,scanner=Scanner('error'))
        self.assertEqual(result['decision'],'incomplete')
        self.assertFalse(result['repeat_prompt_suppressed'])
    def test_queue_limit_is_explicit(self):
        for number in range(100):self.store.enqueue(str(number).encode())
        with self.assertRaises(ValueError):self.store.enqueue(b'overflow')
    def test_absent_slm_is_not_success(self):
        self.assertEqual(analyze('sample',None)['status'],'unavailable')
    def slm_fixture(self, model_sha):
        # El motor está simulado: no depender de binarios/enlaces del sistema.
        engine=Path(self.temp.name)/'llama-completion'
        engine.write_text('#!/bin/sh\nexit 1\n')
        engine.chmod(0o700)
        model=Path(self.temp.name)/'model';model.write_bytes(b'fake')
        cfg=Path(self.temp.name)/'cfg.json'
        cfg.write_text(json.dumps({'llama_cli':str(engine),'model':str(model),'model_sha256':model_sha,'threads':1,'memory_mb':512,'timeout':10}))
        return cfg,engine
    def test_slm_model_mismatch_not_run(self):
        cfg,_=self.slm_fixture('0'*64)
        with patch('immune_local.slm.bounded_run') as runner:
            result=analyze('sample',cfg)
            self.assertEqual(result['status'],'error',result)
            self.assertIn('huella del modelo',result['reason'])
            runner.assert_not_called()
    def test_slm_output_is_only_candidate(self):
        cfg,_=self.slm_fixture(digest(b'fake'))
        with patch('immune_local.slm.bounded_run',return_value=(0,json.dumps({'decision':'review','findings':[{'line':1,'quote':'eval(user_input)','risk':'Entrada ejecutable','condition':'Entrada controlada externamente'}],'complete':True}),'loading model diagnostics')) as runner:
            result=analyze('eval(user_input)',cfg)
            self.assertEqual(result['status'],'candidate',result)
            self.assertFalse(result['active_rules_changed'])
            self.assertIn('--unshare-all',runner.call_args.args[0])
            self.assertTrue(runner.call_args.kwargs['separate_stderr'])
            self.assertIn('--no-display-prompt',runner.call_args.args[0])
            self.assertNotIn('loading model',json.dumps(result['review']))
    def test_slm_symlink_engine_is_rejected_before_runner(self):
        cfg,engine=self.slm_fixture(digest(b'fake'))
        link=Path(self.temp.name)/'linked-engine';link.symlink_to(engine)
        config=json.loads(cfg.read_text());config['llama_cli']=str(link)
        cfg.write_text(json.dumps(config))
        with patch('immune_local.slm.bounded_run') as runner:
            result=analyze('sample',cfg)
            self.assertEqual(result['status'],'error',result)
            self.assertIn('sin enlace',result['reason'])
            runner.assert_not_called()
    def test_clamav_missing_never_clean(self):
        def missing(*args):raise FileNotFoundError()
        self.assertEqual(ClamAVScanner(missing).scan(b'text').status,'unavailable')

class RuntimeTests(unittest.TestCase):
    def test_timeout_kills_auxiliary(self):
        with self.assertRaises(TimeoutError):bounded_run(['/usr/bin/sleep','3'],timeout=0.15)
    def test_timeout_after_closed_output(self):
        with self.assertRaises(TimeoutError):
            bounded_run(['/usr/bin/python3','-c','import os,time; os.close(1); os.close(2); time.sleep(3)'],timeout=.15)
    def test_output_limit(self):
        with self.assertRaises(ValueError):bounded_run(['/usr/bin/yes'],output_limit=1000)
    def test_benign_command(self):
        self.assertEqual(bounded_run(['/usr/bin/printf','benign']),(0,'benign'))
    def test_live_sandbox_no_host_home_or_network(self):
        available=sandbox_probe()
        if not available['available']:self.skipTest('Aislamiento no disponible: '+available['detail'][:150])
        code,out=bounded_run(sandbox_argv(['/usr/bin/python3','-c',
            'import os,socket; assert not os.path.exists("/home"); s=socket.socket(); s.settimeout(.2); assert s.connect_ex(("192.0.2.1",80)) != 0; print("isolated")']))
        self.assertEqual(code,0,out);self.assertIn('isolated',out)
    @unittest.skipUnless(os.environ.get('IMMUNE_TEST_CLAMAV')=='1','Motor real opcional: IMMUNE_TEST_CLAMAV=1')
    def test_real_clamav_eicar_and_control(self):
        # Cadena estandarizada de prueba; no es malware ni se ejecuta.
        eicar=base64.b64decode('WDVPIVAlQEFQWzRcUFpYNTQoUF4pN0NDKTd9JEVJQ0FSLVNUQU5EQVJELUFOVElWSVJVUy1URVNULUZJTEUhJEgrSCo=')
        self.assertEqual(ClamAVScanner().scan(eicar).status,'matched')
        self.assertEqual(ClamAVScanner().scan(b'benign control').status,'no_match')

if __name__=='__main__':unittest.main()
