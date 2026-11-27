"""TTL, identidad, corrupción y reutilización; sin motor real ni malware."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from immune_local.hypothesis_cache import HypothesisCache,cached_analyze,cache_identity
from immune_local.slm_profiles import PROFILES

SAMPLE='def compute(user_input):\n    return eval(user_input)\n'

class CacheTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.model=self.root/'model.gguf';self.model.write_bytes(b'fake model')
        self.engine=self.root/'llama-completion';self.engine.write_text('fake');self.engine.chmod(0o700)
        self.sha=hashlib.sha256(self.model.read_bytes()).hexdigest()
        self.config={'llama_cli':str(self.engine),'model':str(self.model),'model_sha256':self.sha,**PROFILES['cpu_small']}
        self.config_path=self.root/'config.json';self.config_path.write_text(json.dumps(self.config))
        self.path=self.root/'state/cache.sqlite3'
        self.result={'status':'candidate','model_sha256':self.sha,'response_format_valid':True,
            'review':{'decision':'review','findings':[{'line':2,'quote':'return eval(user_input)',
                'risk':'Revisar','condition':'Verificar origen'}],'complete':True},
            'validation':'unverified_hypothesis','active_rules_changed':False,'zero_day_confirmed':False}
    def cache(self,**options):
        cache=HypothesisCache(self.path,**options);self.addCleanup(cache.close);return cache
    def test_second_call_hit_one_connector_call(self):
        with patch('immune_local.hypothesis_cache.analyze',return_value=self.result) as connector:
            first=cached_analyze(SAMPLE,self.config_path,self.path)
            second=cached_analyze(SAMPLE,self.config_path,self.path)
        self.assertEqual(first['cache_status'],'miss_stored');self.assertEqual(second['cache_status'],'hit')
        self.assertEqual(connector.call_count,1);self.assertFalse(second['engine_invoked'])
    def test_hit_has_no_database_writes(self):
        cache=self.cache();cache.put('key',self.result,SAMPLE,self.sha)
        changes=cache.db.total_changes;self.assertIsNotNone(cache.get('key',SAMPLE,self.sha))
        self.assertEqual(cache.db.total_changes,changes)
    def test_expiry_and_backwards_clock(self):
        now=[100];cache=self.cache(ttl_seconds=10,clock=lambda:now[0]);cache.put('key',self.result,SAMPLE,self.sha)
        now[0]=110;self.assertIsNone(cache.get('key',SAMPLE,self.sha))
        now[0]=99;self.assertIsNone(cache.get('key',SAMPLE,self.sha))
    def test_capacity_removes_oldest(self):
        now=[1];cache=self.cache(capacity=2,clock=lambda:now[0])
        for key in ('a','b','c'):cache.put(key,self.result,SAMPLE,self.sha);now[0]+=1
        self.assertEqual(cache.stats()['rows'],2);self.assertIsNone(cache.get('a',SAMPLE,self.sha))
    def test_corrupt_payload_misses(self):
        cache=self.cache();cache.put('key',self.result,SAMPLE,self.sha)
        with cache.db:cache.db.execute("UPDATE hypotheses SET payload='corrupt' WHERE key='key'")
        self.assertIsNone(cache.get('key',SAMPLE,self.sha))
    def test_forged_valid_digest_still_checks_evidence(self):
        cache=self.cache();cache.put('key',self.result,SAMPLE,self.sha)
        value=copy.deepcopy(self.result);value['review']['findings'][0]['quote']='not in sample';payload=json.dumps(value)
        with cache.db:cache.db.execute('UPDATE hypotheses SET payload=?,digest=?',(payload,hashlib.sha256(payload.encode()).hexdigest()))
        self.assertIsNone(cache.get('key',SAMPLE,self.sha))
    def test_invalid_results_not_stored(self):
        cache=self.cache()
        for alteration in ({'status':'error'},{'response_format_valid':False},{'active_rules_changed':True},{'zero_day_confirmed':True}):
            self.assertFalse(cache.put('key',{**self.result,**alteration},SAMPLE,self.sha))
        self.assertEqual(cache.stats()['rows'],0)
    def test_no_finding_is_reused_not_safe(self):
        result={**self.result,'status':'completed_no_finding','review':{'decision':'no_finding','findings':[],'complete':True}}
        cache=self.cache();self.assertTrue(cache.put('key',result,SAMPLE,self.sha))
        self.assertEqual(cache.get('key',SAMPLE,self.sha)['status'],'completed_no_finding')
    def test_error_invocations_not_reused(self):
        with patch('immune_local.hypothesis_cache.analyze',return_value={'status':'invalid_output'}) as connector:
            for _ in range(2):self.assertEqual(cached_analyze(SAMPLE,self.config_path,self.path)['cache_status'],'miss_not_stored')
        self.assertEqual(connector.call_count,2)
    def test_content_change_invalidates_key(self):
        self.assertNotEqual(cache_identity(SAMPLE,self.config),cache_identity(SAMPLE+'# changed\n',self.config))
    def test_config_change_invalidates_key(self):
        self.assertNotEqual(cache_identity(SAMPLE,self.config),cache_identity(SAMPLE,{**self.config,'threads':2}))
    def test_engine_change_invalidates_key(self):
        before=cache_identity(SAMPLE,self.config);self.engine.write_text('different')
        self.assertNotEqual(before,cache_identity(SAMPLE,self.config))
    def test_library_change_invalidates_key(self):
        before=cache_identity(SAMPLE,self.config);(self.root/'libfake.so').write_bytes(b'fake library')
        self.assertNotEqual(before,cache_identity(SAMPLE,self.config))
    def test_changed_model_refuses_even_existing_cache(self):
        with patch('immune_local.hypothesis_cache.analyze',return_value=self.result):cached_analyze(SAMPLE,self.config_path,self.path)
        self.model.write_bytes(b'changed')
        with patch('immune_local.hypothesis_cache.analyze') as connector:result=cached_analyze(SAMPLE,self.config_path,self.path)
        connector.assert_not_called();self.assertEqual(result['cache_status'],'error')
    def test_oversized_sample_does_not_call_connector(self):
        with patch('immune_local.hypothesis_cache.analyze') as connector:result=cached_analyze('a'*1025,self.config_path,self.path)
        connector.assert_not_called();self.assertEqual(result['cache_status'],'error')
    def test_model_change_during_inference_not_stored(self):
        def inference(*args):self.model.write_bytes(b'changed');return self.result
        with patch('immune_local.hypothesis_cache.analyze',side_effect=inference):result=cached_analyze(SAMPLE,self.config_path,self.path)
        self.assertEqual(result['cache_status'],'error');self.assertEqual(self.cache().stats()['rows'],0)
    def test_private_permissions(self):
        self.cache();self.assertEqual(self.path.stat().st_mode&0o777,0o600)
        self.assertEqual(self.path.parent.stat().st_mode&0o777,0o700)
    def test_symlink_database_refused(self):
        self.path.parent.mkdir(mode=0o700);self.path.symlink_to(self.root/'target')
        with self.assertRaises(ValueError):HypothesisCache(self.path)
    def test_unprivate_existing_database_refused_unchanged(self):
        self.cache();self.path.chmod(0o644)
        with self.assertRaises(ValueError):HypothesisCache(self.path)
        self.assertEqual(self.path.stat().st_mode&0o777,0o644)
    def test_reopen_persists_entry(self):
        first=HypothesisCache(self.path);first.put('key',self.result,SAMPLE,self.sha);first.close()
        self.assertIsNotNone(self.cache().get('key',SAMPLE,self.sha))
    def test_payload_excludes_diagnostics_and_full_sample(self):
        cache=self.cache();cache.put('key',{**self.result,'diagnostic':'private_log','sample':SAMPLE},SAMPLE,self.sha)
        payload=cache.db.execute('SELECT payload FROM hypotheses').fetchone()[0]
        self.assertNotIn('private_log',payload);self.assertNotIn('def compute',payload)
        self.assertIn('return eval',payload)
    def test_policy_change_invalidates_key(self):
        from immune_local.hypothesis_cache import file_digest
        before=cache_identity(SAMPLE,self.config)
        def altered(path,*args):
            return 'f'*64 if Path(path).name=='runtime.py' else file_digest(path,*args)
        with patch('immune_local.hypothesis_cache.file_digest',side_effect=altered):
            self.assertNotEqual(before,cache_identity(SAMPLE,self.config))
    def test_locked_cache_reports_error_without_inference(self):
        cache=self.cache();cache.db.execute('BEGIN EXCLUSIVE')
        try:
            with patch('immune_local.hypothesis_cache.analyze') as connector:
                result=cached_analyze(SAMPLE,self.config_path,self.path)
            connector.assert_not_called();self.assertEqual(result['cache_status'],'error')
        finally:cache.db.rollback()
    def test_bad_parameters(self):
        for options in ({'capacity':0},{'capacity':257},{'ttl_seconds':0},{'ttl_seconds':True}):
            with self.subTest(options=options),self.assertRaises(ValueError):HypothesisCache(self.path,**options)

if __name__=='__main__':unittest.main()
