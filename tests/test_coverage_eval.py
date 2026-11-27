"""Verifica que las omisiones y exclusiones no desaparezcan del informe."""
import copy
import tempfile
from pathlib import Path
import unittest
from immune_local.baseline_step4 import analyze_structure as baseline
from immune_local.coverage_eval import evaluate,validate_cases,render_html,summarize

class CoverageTests(unittest.TestCase):
    def dataset(self,code='eval(x)',label='review'):
        return {'dataset':'test','cases':[{'id':'X','label':label,'code':code,'reason':'fixture'}]}
    def test_silent_miss_counted_as_fn(self):
        # Conservar el fallo histórico para verificar que el evaluador lo cuenta.
        result=evaluate(self.dataset('def f(x=eval(value)):\n return x'),analyzer=baseline)
        self.assertEqual(result['summary']['silent_misses'],['X'])
        self.assertEqual(result['summary']['counts_conclusive_only']['fn'],1)
    def test_partial_negative_excluded_not_tn(self):
        result=evaluate(self.dataset('if flag:\n value=1','control'))
        self.assertEqual(result['summary']['scored_conclusive_labeled'],0)
        self.assertEqual(result['summary']['excluded_by_label']['control'],1)
    def test_signal_with_limit_still_partial(self):
        result=evaluate(self.dataset('eval(x)\nif flag:\n pass'))
        self.assertEqual(result['summary']['signals_with_partial_coverage'],1)
        self.assertEqual(result['summary']['scored_conclusive_labeled'],0)
        self.assertEqual(result['summary']['review_cases_with_any_signal']['numerator'],1)
    def test_ambiguous_never_counts_as_tp_or_fp(self):
        result=evaluate(self.dataset(label='ambiguous'))
        self.assertEqual(sum(result['summary']['counts_conclusive_only'].values()),0)
        self.assertEqual(result['summary']['excluded_by_label']['ambiguous'],1)
    def test_conservative_false_alarm_visible(self):
        # La falsa alarma histórica sigue comprobándose contra Paso 4.
        result=evaluate(self.dataset('x="2+3"\neval(x)','control'),analyzer=baseline)
        self.assertEqual(result['summary']['false_alarms'],['X'])
        self.assertEqual(result['summary']['counts_conclusive_only']['fp'],1)
    def test_html_escapes_operator_text(self):
        data=self.dataset();data['dataset']='<script>alert(1)</script>'
        data['cases'][0]['reason']='<img src=x onerror=alert(1)>'
        output=render_html(evaluate(data))
        self.assertNotIn('<script>',output);self.assertNotIn('<img',output)
        self.assertIn('&lt;script&gt;',output)
    def test_duplicate_id_rejected(self):
        data=self.dataset();data['cases']*=2
        with self.assertRaises(ValueError):validate_cases(data)
    def test_invalid_label_rejected(self):
        with self.assertRaises(ValueError):validate_cases(self.dataset(label='safe'))
    def test_oversized_sample_rejected(self):
        with self.assertRaises(ValueError):validate_cases(self.dataset('#'+'x'*12000))
    def test_samples_never_executed(self):
        with tempfile.TemporaryDirectory() as folder:
            target=Path(folder)/'untouched'
            result=evaluate(self.dataset(f'open({str(target)!r},"w").write("sample")'))
            self.assertFalse(target.exists());self.assertFalse(result['samples_executed'])
            self.assertFalse(result['slm_run']);self.assertFalse(result['active_rules_changed'])
    def test_input_not_modified(self):
        data=self.dataset();original=copy.deepcopy(data);evaluate(data)
        self.assertEqual(data,original)

if __name__=='__main__':unittest.main()
