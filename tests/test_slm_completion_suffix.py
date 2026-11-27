"""Regresión del cierre real de llama-completion observado en WSL."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from immune_local.slm import analyze

SAMPLE = '# Fragmento para revisión estática: nunca se ejecuta en las pruebas.\ndef compute(user_input):\n    return eval(user_input)\n'
# Contenido recibido del usuario; no se ha vuelto a ejecutar el GGUF aquí.
RESPONSE = {
    'decision':'review',
    'findings':[{
        'line':2, 'quote':'def compute(user_input):',
        'risk':'Riesgo de ejecución no controlada',
        'condition':'El código evalúa la entrada como código Python, lo que puede permitir ejecutar código malicioso si el usuario proporciona una entrada maliciosa.'}],
    'complete':True}

class CompletionSuffixTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        root=Path(self.temp.name)
        engine=root/'llama-completion';engine.write_text('fake')
        model=root/'model.gguf';model.write_bytes(b'fake')
        self.config=root/'config.json'
        self.config.write_text(json.dumps({'llama_cli':str(engine),'model':str(model),
            'model_sha256':hashlib.sha256(b'fake').hexdigest(),'threads':1,'memory_mb':512,'timeout':10}))
    def tearDown(self):self.temp.cleanup()
    def run_output(self,output):
        with patch('immune_local.slm.bounded_run',return_value=(0,output,'diagnostics')):
            return analyze(SAMPLE,self.config)
    def test_reported_real_response_is_candidate(self):
        result=self.run_output(json.dumps(RESPONSE,indent=2)+' [end of text]\n\n\n')
        self.assertEqual(result['status'],'candidate',result)
        self.assertEqual(result['review'],RESPONSE)
        self.assertTrue(result['transport_suffix_removed'])
        self.assertFalse(result['active_rules_changed'])
        self.assertFalse(result['zero_day_confirmed'])
        self.assertEqual(result['adapter_version'],'0.2.1')
    def test_trailing_ascii_whitespace_is_allowed(self):
        result=self.run_output(json.dumps(RESPONSE)+' [end of text]\r\n\t ')
        self.assertEqual(result['status'],'candidate',result)
    def test_pure_json_still_accepted(self):
        result=self.run_output(json.dumps(RESPONSE)+'\n')
        self.assertEqual(result['status'],'candidate',result)
        self.assertFalse(result['transport_suffix_removed'])
    def test_incomplete_json_with_marker_rejected(self):
        self.assertEqual(self.run_output(json.dumps(RESPONSE)[:-1]+' [end of text]\n')['status'],'invalid_output')
    def test_banner_before_json_rejected(self):
        self.assertEqual(self.run_output('banner\n'+json.dumps(RESPONSE)+' [end of text]\n')['status'],'invalid_output')
    def test_duplicate_marker_rejected(self):
        self.assertEqual(self.run_output(json.dumps(RESPONSE)+' [end of text] [end of text]\n')['status'],'invalid_output')
    def test_additional_trailer_rejected(self):
        self.assertEqual(self.run_output(json.dumps(RESPONSE)+' [end of text]\nother text')['status'],'invalid_output')
    def test_marker_inside_json_string_not_removed(self):
        obj=json.loads(json.dumps(RESPONSE));obj['findings'][0]['risk']='Texto [end of text] dentro de JSON'
        result=self.run_output(json.dumps(obj)+' [end of text]\n')
        self.assertEqual(result['status'],'candidate',result)
        self.assertEqual(result['review']['findings'][0]['risk'],obj['findings'][0]['risk'])

if __name__=='__main__':unittest.main()
