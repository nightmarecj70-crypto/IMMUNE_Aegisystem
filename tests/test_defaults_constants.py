"""Regresiones que evitan confiar en valores cambiados, externos o ambiguos."""
import json
from pathlib import Path
import unittest
from immune_local.code_structure import analyze_structure
from lab_code_progress import compare

class DefaultConstantTests(unittest.TestCase):
    def signal(self,code):return bool(analyze_structure(code)['operations'])
    def test_positional_default_eval(self):self.assertTrue(self.signal('def f(x=eval(value)):\n return x'))
    def test_keyword_default_eval(self):self.assertTrue(self.signal('def f(*, x=eval(value)):\n return x'))
    def test_async_default_eval(self):self.assertTrue(self.signal('async def f(x=eval(value)):\n return x'))
    def test_default_outer_scope_before_parameter(self):self.assertTrue(self.signal('def f(eval=eval(value)):\n return eval'))
    def test_constant_default_no_signal(self):self.assertFalse(self.signal('def f(x=eval("2+3")):\n return x'))
    def test_default_does_not_fix_parameter_value(self):self.assertTrue(self.signal('def f(x="2+3"):\n return eval(x)'))
    def test_module_constant(self):self.assertFalse(self.signal('x="2+3"\neval(x)'))
    def test_local_constant(self):self.assertFalse(self.signal('def f():\n x="2+3"\n return eval(x)'))
    def test_alias_constant(self):self.assertFalse(self.signal('x="2+3"\ny=x\neval(y)'))
    def test_reassignment_invalidates(self):self.assertTrue(self.signal('x="2+3"\nx=user_input\neval(x)'))
    def test_augmented_assignment_invalidates(self):self.assertTrue(self.signal('x="2+3"\nx+=extra\neval(x)'))
    def test_deleted_constant_invalidates(self):self.assertTrue(self.signal('x="2+3"\ndel x\neval(x)'))
    def test_unknown_call_invalidates(self):self.assertTrue(self.signal('x="2+3"\nunknown()\neval(x)'))
    def test_branch_invalidates(self):self.assertTrue(self.signal('x="2+3"\nif flag:\n x=payload\neval(x)'))
    def test_branch_call_invalidates(self):self.assertTrue(self.signal('x="2+3"\nif flag:\n mutate()\neval(x)'))
    def test_global_constant_not_inherited_into_function(self):self.assertTrue(self.signal('x="2+3"\ndef f():\n return eval(x)\nx=payload'))
    def test_parameter_shadows_constant(self):self.assertTrue(self.signal('x="2+3"\ndef f(x):\n return eval(x)'))
    def test_constant_alias_snapshot_not_reference(self):self.assertFalse(self.signal('x="2+3"\ny=x\nx=payload\neval(y)'))
    def test_non_arithmetic_literal_still_flagged(self):self.assertTrue(self.signal('x="function()"\neval(x)'))
    def test_constant_attribute_does_not_crash(self):self.assertTrue(self.signal('x="2+3"\nx= x.unknown\neval(x)'))
    def test_named_assignment_does_not_keep_constant(self):self.assertTrue(self.signal('x="2+3"\n(x:=payload)\neval(x)'))
    def test_no_arbitrary_expression_evaluation(self):self.assertTrue(self.signal('x="2"+"+3"\neval(x)'))
    def test_shell_literal_not_exempted(self):self.assertTrue(self.signal('import subprocess\nsubprocess.run("printf demo",shell=True)'))
    def test_fixed_dataset_transitions(self):
        root=Path(__file__).resolve().parents[1]
        data=json.loads((root/'examples/coverage_cases_v1.json').read_text())
        before,after,changes=compare(data)
        self.assertEqual({r['id'] for r in changes},{'P08','B05'})
        self.assertEqual(before['summary']['counts_conclusive_only'],{'tp':4,'fp':2,'tn':4,'fn':1})
        self.assertEqual(after['summary']['counts_conclusive_only'],{'tp':5,'fp':1,'tn':5,'fn':0})
        self.assertEqual(after['summary']['partial_cases'],7)

if __name__=='__main__':unittest.main()
