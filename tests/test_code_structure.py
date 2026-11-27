"""Regresiones semánticas limitadas, sin ejecutar los fragmentos."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from immune_local.code_structure import analyze_structure,assess_evidence
from immune_local.cli import main
from lab_code_precision import run,summarize

class StructureTests(unittest.TestCase):
    def codes(self,text):return [x['code'] for x in analyze_structure(text)['operations']]
    def test_parameter_eval_detected(self):self.assertIn('dynamic_execution_review',self.codes('def f(x):\n return eval(x)'))
    def test_literal_arithmetic_not_flagged(self):self.assertEqual(self.codes('eval("2 + 3")'),[])
    def test_constant_non_arithmetic_not_globally_trusted(self):self.assertTrue(self.codes('eval("function()")'))
    def test_docstring_and_comment_not_call(self):self.assertEqual(self.codes('"""eval(x)"""\n# exec(x)\nx="pickle.loads(x)"'),[])
    def test_shell_true_detected(self):self.assertTrue(self.codes('import subprocess\nsubprocess.run(value,shell=True)'))
    def test_fixed_list_without_shell(self):self.assertEqual(self.codes('import subprocess\nsubprocess.run(["printf","x"],shell=False)'),[])
    def test_shell_false_not_universal_exemption(self):self.assertTrue(self.codes('import subprocess\nsubprocess.run(command,shell=False)'))
    def test_unknown_shell_parameter(self):self.assertTrue(self.codes('import subprocess\nsubprocess.run(["echo"],shell=flag)'))
    def test_pickle_alias(self):self.assertIn('pickle_deserialization_review',self.codes('import pickle as p\np.loads(data)'))
    def test_from_import_alias(self):self.assertTrue(self.codes('from pickle import loads as decode\ndecode(data)'))
    def test_eval_local_alias(self):self.assertTrue(self.codes('def f(x):\n e=eval\n return e(x)'))
    def test_alias_reassigned_invalidated(self):self.assertEqual(self.codes('e=eval\ne=object\ne(x)'),[])
    def test_shadowed_builtin_parameter(self):self.assertEqual(self.codes('def f(eval,x):\n return eval(x)'),[])
    def test_local_assignment_shadows_before_use(self):self.assertEqual(self.codes('def f(x):\n eval(x)\n eval=other'),[])
    def test_scopes_do_not_leak_aliases(self):self.assertEqual(self.codes('def a():\n x=eval\ndef b(v):\n x(v)'),[])
    def test_branches_are_incomplete_not_safe(self):
        r=analyze_structure('if flag:\n eval(x)');self.assertEqual(r['status'],'review');self.assertIsNone(r['safe'])
        self.assertIn('control_flow_not_resolved',r['limitations'])
        self.assertFalse(r['operations'][0]['execution_confirmed'])
    def test_syntax_failure_is_incomplete(self):self.assertEqual(analyze_structure('def :')['status'],'incomplete')
    def test_oversize_is_incomplete(self):self.assertEqual(analyze_structure('#'+'x'*12000)['status'],'incomplete')
    def test_multiline_call_location(self):
        r=analyze_structure('eval(\n value\n)');self.assertEqual(r['operations'][0]['end_line'],3)
    def test_annotations_not_security_signal(self):self.assertEqual(self.codes('def add(a,b):\n return a+b'),[])
    def test_sample_is_never_executed(self):
        with tempfile.TemporaryDirectory() as temp:
            target=Path(temp)/'not_created'
            analyze_structure(f'open({str(target)!r},"w").write("x")')
            self.assertFalse(target.exists())

class EvidenceTests(unittest.TestCase):
    def assess(self,text,line,quote):
        return assess_evidence(text,{'status':'candidate','review':{'findings':[{'line':line,'quote':quote}]}})
    def test_import_quote_unverified(self):
        r=self.assess('import subprocess\nsubprocess.run(x,shell=True)',1,'import subprocess')
        self.assertEqual(r['status'],'unverified');self.assertIsNone(r['safe'])
    def test_actual_operation_matched_not_reasoning_validated(self):
        r=self.assess('eval(x)',1,'eval(x)');self.assertEqual(r['status'],'operation_matched');self.assertFalse(r['reasoning_validated'])
    def test_definition_quote_not_operation(self):
        self.assertEqual(self.assess('def f(x):\n return eval(x)',1,'def f(x):')['status'],'unverified')
    def test_literal_no_structural_support(self):self.assertEqual(self.assess('eval("2+3")',1,'eval("2+3")')['status'],'unverified')
    def test_docstring_same_line_with_call_not_supported(self):
        self.assertEqual(self.assess('"eval(bad)"; eval(x)',1,'eval(bad)')['status'],'unverified')
    def test_invalid_model_output_never_scored_clean(self):
        self.assertEqual(assess_evidence('eval(x)',{'status':'invalid_output'})['status'],'not_assessed')
    def test_rejected_hypothesis_excluded_from_metrics(self):
        fake=lambda *a:{'status':'candidate','review':{'findings':[{'line':1,'quote':'def f(x):'}]}}
        with contextlib.redirect_stdout(io.StringIO()):rows=run([('X',False,'def f(x):\n return x')],'fake',fake)
        result=summarize(rows)
        self.assertEqual(result['slm_raw']['counts']['fp'],1)
        self.assertEqual(result['slm_operation_match']['scored'],0)
        self.assertEqual(result['slm_operation_match']['counts']['tn'],0)
    def test_cli_structure_only_never_loads_model(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'example.py';path.write_text('eval(x)')
            out=io.StringIO()
            with patch('immune_local.cli.harden',return_value={}),patch('immune_local.cli.analyze') as model,contextlib.redirect_stdout(out):
                result=main(['--state',str(Path(temp)/'state'),'review-code',str(path)])
            self.assertEqual(result,0);model.assert_not_called()
            self.assertEqual(json.loads(out.getvalue())['structure']['status'],'review')

if __name__=='__main__':unittest.main()
