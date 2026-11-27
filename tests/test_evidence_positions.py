"""Regresiones de cita amplia, posiciones UTF-8 y revisión sin inferencia."""
import hashlib
import unittest
from immune_local.code_structure import analyze_structure,assess_evidence
from recheck_code_report import recheck
from lab_code_precision import CASES

class PositionTests(unittest.TestCase):
    def status(self,text,line,quote):
        return assess_evidence(text,{'status':'candidate','review':{'findings':[{'line':line,'quote':quote}]}})['status']
    def test_return_includes_call(self):self.assertEqual(self.status('def f(x):\n return eval(x)',2,'return eval(x)'),'operation_matched')
    def test_import_still_unverified(self):self.assertEqual(self.status('import subprocess\nsubprocess.run(x,shell=True)',1,'import subprocess'),'unverified')
    def test_same_text_only_in_comment_does_not_match(self):self.assertEqual(self.status('eval(x); # note eval(x)',1,'note eval(x)'),'unverified')
    def test_ambiguous_quote_not_silently_relocated(self):self.assertEqual(self.status('"eval(x)"; eval(x)',1,'eval(x)'),'unverified')
    def test_unicode_prefix_uses_byte_columns(self):self.assertEqual(self.status('é="ñ"; value=eval(x)',1,'value=eval(x)'),'operation_matched')
    def test_quote_on_wrong_line_rejected(self):self.assertEqual(self.status('def f(x):\n return eval(x)',1,'return eval(x)'),'unverified')
    def test_multiline_opening_call(self):self.assertEqual(self.status('def f(x):\n return eval(\n  x\n )',2,'return eval('),'operation_matched')
    def row(self):
        identifier,label,text=CASES[0]
        return {'id':identifier,'sha256':hashlib.sha256(text.encode()).hexdigest(),
                'structure_seconds':0.001,'slm_seconds':25,
                'slm':{'status':'candidate','review':{'decision':'review','complete':True,'findings':[
                    {'line':2,'quote':'return eval(user_input)','risk':'Input evaluation','condition':'External input'}]}}}
    def test_replay_s01_supported_no_policy_change(self):
        result=recheck({'details':[self.row()]})
        self.assertEqual(result['groups']['regression']['slm_operation_match']['counts']['tp'],1)
        self.assertFalse(result['active_rules_changed'])
    def test_mismatched_sample_rejected(self):
        row=self.row();row['sha256']='0'*64
        with self.assertRaises(ValueError):recheck({'details':[row]})

if __name__=='__main__':unittest.main()
