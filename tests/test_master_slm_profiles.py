"""GGUF ficticio y motor doblado: jamás inferencia real en pruebas unitarias."""
import hashlib
import json
import os
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
from immune_local.slm_profiles import inspect_model,configure_profile,PROFILES
from immune_local.slm import analyze,load_config


def string(value):
    raw=value.encode();return struct.pack('<Q',len(raw))+raw


def fixture(architecture='qwen2',file_type=15):
    return b'GGUF'+struct.pack('<IQQ',3,1,2)+string('general.architecture')+struct.pack('<I',8)+string(architecture)+string('general.file_type')+struct.pack('<II',4,file_type)


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.model=self.root/'fake.gguf';self.model.write_bytes(fixture())
        self.engine=self.root/'llama-completion';self.engine.write_text('motor ficticio no ejecutado');self.engine.chmod(0o700)
        self.config=self.root/'profile.json'
    def configure(self,profile='cpu_small'):
        return configure_profile(self.engine,self.model,self.config,hashlib.sha256(self.model.read_bytes()).hexdigest(),profile)
    def test_metadata_and_digest(self):
        report=inspect_model(self.model)
        self.assertEqual(report['metadata']['general.architecture'],'qwen2')
        self.assertEqual(report['metadata']['general.file_type'],15)
        self.assertEqual(report['sha256'],hashlib.sha256(self.model.read_bytes()).hexdigest())
        self.assertFalse(report['tensor_payload_validated'])
    def test_bad_magic(self):
        self.model.write_bytes(b'BAD!'+fixture()[4:])
        with self.assertRaises(ValueError):inspect_model(self.model)
    def test_truncated(self):
        self.model.write_bytes(fixture()[:-1])
        with self.assertRaises(ValueError):inspect_model(self.model)
    def test_bad_version(self):
        self.model.write_bytes(b'GGUF'+struct.pack('<IQQ',99,1,0))
        with self.assertRaises(ValueError):inspect_model(self.model)
    def test_huge_metadata_count(self):
        self.model.write_bytes(b'GGUF'+struct.pack('<IQQ',3,1,1000000))
        with self.assertRaises(ValueError):inspect_model(self.model)
    def test_huge_string_rejected_without_allocation(self):
        self.model.write_bytes(b'GGUF'+struct.pack('<IQQQ',3,1,1,2**40))
        with self.assertRaises(ValueError):inspect_model(self.model)
    def test_duplicate_keys(self):
        pair=string('general.file_type')+struct.pack('<II',4,15)
        self.model.write_bytes(b'GGUF'+struct.pack('<IQQ',3,1,2)+pair+pair)
        with self.assertRaises(ValueError):inspect_model(self.model)
    def test_array_skipped_without_retaining_tokens(self):
        pair=string('tokenizer.ggml.tokens')+struct.pack('<IIQ',9,8,2)+string('alpha')+string('beta')
        self.model.write_bytes(b'GGUF'+struct.pack('<IQQ',3,1,1)+pair)
        self.assertEqual(inspect_model(self.model)['metadata'],{})
    def test_model_symlink_refused(self):
        link=self.root/'link';link.symlink_to(self.model)
        with self.assertRaises(ValueError):inspect_model(link)
    def test_profile_written_private(self):
        report=self.configure();self.assertEqual(load_config(self.config)['context_tokens'],2048)
        self.assertFalse(self.config.stat().st_mode&0o077);self.assertFalse(report['inference_run'])
    def test_balanced_profile(self):
        self.configure('cpu_balanced');self.assertEqual(load_config(self.config)['threads'],2)
    def test_existing_config_preserved(self):
        self.configure();original=self.config.read_bytes()
        with self.assertRaises(FileExistsError):self.configure()
        self.assertEqual(self.config.read_bytes(),original)
    def test_wrong_hash_no_config(self):
        with self.assertRaises(ValueError):configure_profile(self.engine,self.model,self.config,'0'*64)
        self.assertFalse(self.config.exists())
    def test_unknown_architecture_rejected(self):
        self.model.write_bytes(fixture('llama'))
        with self.assertRaises(ValueError):self.configure()
    def test_unquantized_declared_type_rejected(self):
        self.model.write_bytes(fixture(file_type=0))
        with self.assertRaises(ValueError):self.configure()
    def test_wrong_engine_name(self):
        wrong=self.root/'llama-cli';wrong.write_text('fake');wrong.chmod(0o700)
        with self.assertRaises(ValueError):configure_profile(wrong,self.model,self.config,'0'*64)
    def test_new_limits_apply_to_command(self):
        self.configure()
        response=json.dumps({'decision':'no_finding','findings':[],'complete':True})
        with patch('immune_local.slm.bounded_run',return_value=(0,response,'')) as run:
            result=analyze('a=1',self.config)
        argv=run.call_args.args[0];command=argv[argv.index('--')+1:]
        for flag,value in (('-c','2048'),('-n','256'),('-b','128'),('-ub','32'),('-ngl','0')):
            self.assertEqual(command[command.index(flag)+1],value)
        self.assertEqual(run.call_args.kwargs['memory_mb'],2048)
        self.assertTrue(result['resource_profile_applied']);self.assertEqual(result['status'],'completed_no_finding')
    def test_oversized_input_no_inference_no_truncation(self):
        self.configure()
        with patch('immune_local.slm.bounded_run') as run:
            result=analyze('a'*1025,self.config)
        run.assert_not_called();self.assertEqual(result['status'],'inconclusive');self.assertFalse(result['inference_run'])
    def test_invalid_new_limits(self):
        self.configure();config=json.loads(self.config.read_text())
        for key,value in (('context_tokens',0),('max_tokens',True),('gpu_layers',1),('microbatch_tokens',129)):
            altered={**config,key:value};self.config.write_text(json.dumps(altered))
            with self.subTest(key=key),self.assertRaises(ValueError):load_config(self.config)
    def test_partial_profile_rejected(self):
        self.configure();config=json.loads(self.config.read_text());del config['gpu_layers']
        self.config.write_text(json.dumps(config))
        with self.assertRaises(ValueError):load_config(self.config)
    def test_changed_model_stops_before_engine(self):
        self.configure();self.model.write_bytes(fixture()+b'changed')
        with patch('immune_local.slm.bounded_run') as run:result=analyze('a=1',self.config)
        run.assert_not_called();self.assertEqual(result['status'],'error')
    def test_invalid_json_still_rejected(self):
        self.configure()
        with patch('immune_local.slm.bounded_run',return_value=(0,'bad json','')):
            self.assertEqual(analyze('a=1',self.config)['status'],'invalid_output')
    def test_legacy_config_keeps_defaults(self):
        config={'llama_cli':str(self.engine),'model':str(self.model),'model_sha256':hashlib.sha256(self.model.read_bytes()).hexdigest(),
                'threads':2,'memory_mb':4096,'timeout':300}
        self.config.write_text(json.dumps(config))
        with patch('immune_local.slm.bounded_run',return_value=(0,json.dumps({'decision':'no_finding','findings':[],'complete':True}),'')) as run:
            result=analyze('a=1',self.config)
        command=run.call_args.args[0]
        self.assertEqual(command[command.index('-c')+1],'4096');self.assertNotIn('-ngl',command)
        self.assertEqual(result['adapter_version'],'0.2.1')

if __name__=='__main__':unittest.main()
