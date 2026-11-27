"""Contrastes para que reducir alertas no introduzca exenciones generales."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from immune_local import code_structure_current as current
from immune_local.code_structure_step02 import analyze_structure as old
from immune_local.calibration_audit import build_report,render_report,write_report,ROOT

class CalibrationTests(unittest.TestCase):
    def signal(self,text):return bool(current.analyze_structure(text)['operations'])
    def test_division_literal(self):
        for expr in ('12 / 3','19 // 3','19 % 3','-(8 / 2) + 1'):
            with self.subTest(expr=expr):self.assertFalse(self.signal('eval('+repr(expr)+')'))
    def test_original_version_keeps_division_alert(self):
        self.assertTrue(old('eval("12 / 3")')['operations'])
    def test_arithmetic_never_executed(self):
        with patch('builtins.eval',side_effect=AssertionError('No ejecutar')):
            self.assertFalse(self.signal('eval("12 / 0")'))
    def test_names_calls_attributes_not_exempted(self):
        for expr in ('value / 3','action() / 3','obj.value / 3','__import__("os")'):
            with self.subTest(expr=expr):self.assertTrue(self.signal('eval('+repr(expr)+')'))
    def test_power_not_exempted(self):self.assertTrue(self.signal('eval("2 ** 1000000")'))
    def test_non_numeric_constants_not_exempted(self):
        for expr in ('True + 1','"hello"','None'):
            with self.subTest(expr=expr):self.assertTrue(self.signal('eval('+repr(expr)+')'))
    def test_long_string_not_exempted(self):self.assertTrue(self.signal('eval('+repr('1+'*110+'1')+')'))
    def test_dynamic_input_not_exempted(self):self.assertTrue(self.signal('eval(payload)'))
    def test_constant_alias_arithmetic(self):self.assertFalse(self.signal('formula="21 / 7"\neval(formula)'))
    def test_exec_not_exempted(self):self.assertTrue(self.signal('exec("12 / 3")'))
    def test_false_branch_ignored(self):self.assertFalse(self.signal('if False:\n    eval(payload)'))
    def test_true_else_ignored(self):self.assertFalse(self.signal('if True:\n    pass\nelse:\n    eval(payload)'))
    def test_selected_branches_retained(self):
        for code in ('if True:\n    eval(payload)', 'if False:\n    pass\nelse:\n    eval(payload)'):
            with self.subTest(code=code):self.assertTrue(self.signal(code))
    def test_variable_condition_retained(self):self.assertTrue(self.signal('if flag:\n    eval(payload)'))
    def test_condition_side_effect_retained(self):self.assertTrue(self.signal('if (eval(payload),False)[1]:\n    pass'))
    def test_non_boolean_literal_not_pruned(self):
        for condition in ('0','""','None'):
            with self.subTest(condition=condition):self.assertTrue(self.signal('if '+condition+':\n    eval(payload)'))
    def test_unreachable_module_binding_does_not_hide_builtin(self):
        self.assertTrue(self.signal('if False:\n    eval=callback\neval(payload)'))
    def test_function_binding_stays_local(self):
        result=current.analyze_structure('def f(payload):\n    if False:\n        eval=callback\n    return eval(payload)')
        self.assertFalse(result['operations']);self.assertIn('unresolved_call',result['limitations'])
    def test_selected_binding_does_not_invent_builtin(self):
        result=current.analyze_structure('if True:\n    eval=callback\neval(payload)')
        self.assertFalse(result['operations']);self.assertIn('unresolved_call',result['limitations'])
    def test_nested_literal_else_retained(self):
        self.assertTrue(self.signal('if False:\n    pass\nelif False:\n    pass\nelse:\n    eval(payload)'))
    def test_partial_coverage_stays_visible(self):
        result=current.analyze_structure('if False:\n    eval(payload)')
        self.assertIsNone(result['safe']);self.assertIn('control_flow_not_resolved',result['limitations'])
    def test_shell_literal_stays_review(self):
        self.assertTrue(self.signal('import subprocess\nsubprocess.run("printf hello",shell=True)'))
    def test_shell_variable_stays_review(self):
        self.assertTrue(self.signal('import subprocess\nsubprocess.run(command,shell=True)'))
    def test_shell_false_fixed_control(self):
        self.assertFalse(self.signal('import subprocess\nsubprocess.run(["printf","hello"],shell=False)'))
    def test_unresolved_while_stays_review(self):self.assertTrue(self.signal('while flag:\n    eval(payload)'))
    def test_known_case_accounting(self):
        group=build_report()['groups']['known']
        self.assertEqual(group['transitions'],['K09','K10'])
        self.assertEqual(group['before']['all_cases']['control']['with_signal'],['K03','K09','K10'])
        self.assertEqual(group['after']['all_cases']['control']['with_signal'],['K03'])
        self.assertEqual(len(group['after']['all_cases']['review']['with_signal']),10)
        self.assertEqual(group['after']['summary']['partial_cases'],11)
    def test_contrast_signals_match_declared_scope(self):
        group=build_report()['groups']['contrasts']
        for row in group['details']:
            with self.subTest(id=row['id']):self.assertEqual(row['after']['signal'],row['label']=='review')
    def test_scope_flags_truthful(self):
        report=build_report()
        self.assertEqual(report['regression_check'],'passed');self.assertTrue(report['analyzer_changed'])
        for key in ('samples_executed','slm_run','active_rules_changed','zero_day_confirmed','independent_validation'):
            self.assertFalse(report[key])
    def test_html_escapes_case_id(self):
        report=build_report();report['groups']['known']['details'][0]['id']='<script>alert(1)</script>'
        rendered=render_report(report)
        self.assertNotIn('<script>',rendered);self.assertIn('&lt;script&gt;',rendered)
    def test_report_round_trip(self):
        with tempfile.TemporaryDirectory() as temp:
            report=build_report();folder=write_report(report,temp)
            self.assertEqual(json.loads((folder/'report.json').read_text()),report)
            self.assertIn('Paso 3',(folder/'report.html').read_text())
    def test_changed_reference_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'examples').mkdir();(root/'examples/transfer_cases_v1.json').write_text('{}')
            with self.assertRaises(ValueError):build_report(root)
    def test_current_cli_uses_calibrated_analyzer(self):
        with tempfile.TemporaryDirectory() as temp:
            result=subprocess.run([sys.executable,str(ROOT/'immune.py'),'--state',temp,
                'review-code',str(ROOT/'examples/master03_control.txt')],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            payload=json.loads(result.stdout)
            self.assertIn('master-03.0',result.stdout);self.assertNotIn('dynamic_execution_review',result.stdout)
    def test_new_source_changes_cache_policy(self):
        from immune_local.result_cache import policy_key
        self.assertEqual(len(policy_key()),64)
        with patch('pathlib.Path.read_bytes',return_value=b'different policy'):
            self.assertNotEqual(policy_key(),self._policy_before)
    def setUp(self):
        from immune_local.result_cache import policy_key
        self._policy_before=policy_key()

if __name__=='__main__':unittest.main()
