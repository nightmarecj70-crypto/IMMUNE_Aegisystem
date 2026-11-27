"""Señales posibles en flujo no resuelto; nunca ejecución confirmada."""
import json
from pathlib import Path
import unittest
from immune_local.code_structure import analyze_structure
from lab_branch_progress import compare

class BranchScanTests(unittest.TestCase):
    def check(self,source):return analyze_structure(source)
    def signal(self,source):return bool(self.check(source)['operations'])
    def test_if_body(self):self.assertTrue(self.signal('if flag:\n eval(x)'))
    def test_else_body(self):self.assertTrue(self.signal('if flag:\n pass\nelse:\n exec(x)'))
    def test_elif_body(self):self.assertTrue(self.signal('if flag:\n pass\nelif other:\n eval(x)'))
    def test_condition_call(self):self.assertTrue(self.signal('if eval(x):\n pass'))
    def test_for_body(self):self.assertTrue(self.signal('for item in items:\n exec(item)'))
    def test_for_iterable_call(self):self.assertTrue(self.signal('for item in eval(x):\n pass'))
    def test_while_condition(self):self.assertTrue(self.signal('while eval(x):\n pass'))
    def test_loop_else(self):self.assertTrue(self.signal('for x in items:\n pass\nelse:\n eval(payload)'))
    def test_async_for_body(self):self.assertTrue(self.signal('async def f(items):\n async for item in items:\n  eval(item)'))
    def test_nested_flow_context(self):
        result=self.check('if flag:\n for item in items:\n  eval(item)')
        self.assertEqual(result['operations'][0]['flow_context'],['if_body','loop_body'])
        self.assertFalse(result['operations'][0]['execution_confirmed'])
    def test_unreachable_branch_not_asserted_executed(self):
        result=self.check('if False:\n eval(x)')
        self.assertTrue(result['operations']);self.assertIn('control_flow_not_resolved',result['limitations'])
    def test_empty_loop_not_asserted_executed(self):
        result=self.check('for x in []:\n eval(x)')
        self.assertTrue(result['operations']);self.assertFalse(result['operations'][0]['execution_confirmed'])
    def test_no_cross_branch_alias_leak(self):
        self.assertFalse(self.signal('if flag:\n action=eval\nelse:\n action(x)'))
    def test_branch_alias_locally_resolves(self):self.assertTrue(self.signal('if flag:\n action=eval\n action(x)'))
    def test_branch_alias_not_promoted_after_merge(self):
        r=self.check('if flag:\n action=eval\naction(x)');self.assertFalse(r['operations']);self.assertIn('unresolved_call',r['limitations'])
    def test_constants_not_trusted_across_branch(self):self.assertTrue(self.signal('x="2+3"\nif flag:\n x=data\neval(x)'))
    def test_local_branch_constant(self):
        r=self.check('if flag:\n x="2+3"\n eval(x)');self.assertFalse(r['operations']);self.assertEqual(r['status'],'incomplete')
    def test_loop_changed_constant(self):self.assertTrue(self.signal('x="2+3"\nwhile flag:\n eval(x)\n x=data'))
    def test_loop_target_shadows_builtin(self):
        r=self.check('for eval in funcs:\n eval(x)');self.assertFalse(r['operations']);self.assertIn('unresolved_call',r['limitations'])
    def test_class_signal_keeps_dispatch_limit(self):
        result=self.check('class X:\n def f(self):\n  eval(x)')
        self.assertEqual(result['status'],'review')
        self.assertIn('class_dispatch_not_resolved',result['limitations'])
        self.assertFalse(result['operations'][0]['execution_confirmed'])
    def test_partial_signal_excluded_from_full_counts(self):
        from immune_local.coverage_eval import evaluate
        r=evaluate({'dataset':'flow','cases':[{'id':'X','label':'review','code':'if flag:\n eval(x)','reason':'test'}]})
        self.assertEqual(r['summary']['signals_with_partial_coverage'],1)
        self.assertEqual(r['summary']['scored_conclusive_labeled'],0)
    def test_fixed_dataset_changes(self):
        root=Path(__file__).resolve().parents[1]
        before,after,changes=compare(json.loads((root/'examples/coverage_cases_v1.json').read_text()))
        self.assertEqual({x['id'] for x in changes},{'P05','P06'})
        self.assertEqual(after['summary']['partial_cases'],7)
        self.assertEqual(after['summary']['counts_conclusive_only'],before['summary']['counts_conclusive_only'])
        self.assertEqual(after['summary']['review_cases_with_any_signal'],{'numerator':7,'denominator':8})

if __name__=='__main__':unittest.main()
