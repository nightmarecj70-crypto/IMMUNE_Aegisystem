"""Regresiones de clases: no confundir atributos con nombres léxicos."""
import json
from pathlib import Path
import unittest
from immune_local.code_structure import analyze_structure
from lab_class_progress import compare

class ClassScanTests(unittest.TestCase):
    def result(self,code):return analyze_structure(code)
    def signal(self,code):return bool(self.result(code)['operations'])
    def test_instance_method(self):self.assertTrue(self.signal('class X:\n def f(self,x):\n  return eval(x)'))
    def test_async_method(self):self.assertTrue(self.signal('class X:\n async def f(self,x):\n  return eval(x)'))
    def test_static_method(self):self.assertTrue(self.signal('class X:\n @staticmethod\n def f(x):\n  return eval(x)'))
    def test_class_method(self):self.assertTrue(self.signal('class X:\n @classmethod\n def f(cls,x):\n  return eval(x)'))
    def test_class_body(self):self.assertTrue(self.signal('class X:\n value=eval(data)'))
    def test_method_default(self):self.assertTrue(self.signal('class X:\n def f(self,x=eval(data)):\n  return x'))
    def test_method_default_uses_class_namespace(self):self.assertFalse(self.signal('class X:\n eval=other\n def f(self,x=eval(data)):\n  return x'))
    def test_class_attribute_does_not_shadow_method_builtin(self):self.assertTrue(self.signal('class X:\n eval=other\n def f(self,x):\n  return eval(x)'))
    def test_method_named_eval_not_builtin_binding(self):self.assertTrue(self.signal('class X:\n def eval(self,x):\n  return eval(x)'))
    def test_method_parameter_shadows_builtin(self):self.assertFalse(self.signal('class X:\n def f(self,eval,x):\n  return eval(x)'))
    def test_local_assignment_shadows_builtin(self):self.assertFalse(self.signal('class X:\n def f(self,x):\n  eval=other\n  return eval(x)'))
    def test_self_attribute_unresolved(self):
        r=self.result('class X:\n def f(self,x):\n  return self.eval(x)')
        self.assertFalse(r['operations']);self.assertIn('unresolved_call',r['limitations'])
    def test_cls_attribute_unresolved(self):self.assertFalse(self.signal('class X:\n def f(cls,x):\n  return cls.eval(x)'))
    def test_module_import_visible_in_method(self):self.assertTrue(self.signal('import pickle as p\nclass X:\n def f(self,x):\n  return p.loads(x)'))
    def test_class_import_not_bare_name_in_method(self):self.assertFalse(self.signal('class X:\n import pickle as p\n def f(self,x):\n  return p.loads(x)'))
    def test_method_local_import(self):self.assertTrue(self.signal('class X:\n def f(self,x):\n  import pickle as p\n  return p.loads(x)'))
    def test_attributes_do_not_leak_outside(self):self.assertFalse(self.signal('class X:\n action=eval\naction(x)'))
    def test_nested_class_not_inherit_outer_attributes(self):self.assertTrue(self.signal('class X:\n eval=other\n class Y:\n  value=eval(data)'))
    def test_nested_local_not_mask_outer_eval(self):self.assertTrue(self.signal('class X:\n def f(self,x):\n  def inner():\n   eval=other\n  return eval(x)'))
    def test_branch_method_lexical_env_preserved(self):self.assertTrue(self.signal('class X:\n eval=other\n if flag:\n  def f(self,x):\n   return eval(x)'))
    def test_method_branch_context(self):
        r=self.result('class X:\n def f(self,x):\n  if flag:\n   eval(x)')
        self.assertEqual(r['operations'][0]['flow_context'],['class:X','method:f','if_body'])
        self.assertFalse(r['operations'][0]['execution_confirmed'])
    def test_base_expression(self):self.assertTrue(self.signal('class X(eval(data)):\n pass'))
    def test_class_decorator_expression(self):self.assertTrue(self.signal('@decorator(eval(data))\nclass X:\n pass'))
    def test_inheritance_remains_partial(self):
        r=self.result('class X(Base):\n def f(self,x):\n  return eval(x)')
        self.assertIn('inheritance_not_resolved',r['limitations']);self.assertIsNone(r['safe'])
    def test_metaclass_remains_partial(self):self.assertIn('metaclass_options_not_resolved',self.result('class X(metaclass=Meta):\n pass')['limitations'])
    def test_control_method_no_signal_not_safe(self):
        r=self.result('class X:\n def add(self,a,b):\n  return a+b')
        self.assertFalse(r['operations']);self.assertEqual(r['status'],'incomplete')
    def test_local_constant_in_method(self):self.assertFalse(self.signal('class X:\n def f(self):\n  x="2+3"\n  return eval(x)'))
    def test_class_constant_not_trusted_as_bare_method_name(self):self.assertTrue(self.signal('class X:\n x="2+3"\n def f(self):\n  return eval(x)'))
    def test_fixed_dataset_only_p07(self):
        root=Path(__file__).resolve().parents[1]
        before,after,changes=compare(json.loads((root/'examples/coverage_cases_v1.json').read_text()))
        self.assertEqual([r['id'] for r in changes],['P07'])
        self.assertEqual(after['summary']['review_cases_with_any_signal'],{'numerator':8,'denominator':8})
        self.assertEqual(after['summary']['partial_cases'],7)
        self.assertEqual(after['summary']['signals_with_partial_coverage'],3)
        self.assertEqual(before['summary']['counts_conclusive_only'],after['summary']['counts_conclusive_only'])

if __name__=='__main__':unittest.main()
