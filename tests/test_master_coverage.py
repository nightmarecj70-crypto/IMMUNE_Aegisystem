"""Contrastes del Paso maestro 2. Las muestras son texto, jamás se ejecutan."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from immune_local.code_structure_current import analyze_structure
from immune_local.code_structure import analyze_structure as baseline
from immune_local.storage import Store
from immune_local.result_cache import ResultCache, review_cached, policy_key

ROOT = Path(__file__).resolve().parents[1]

class CurrentStructureTests(unittest.TestCase):
    def codes(self, text):
        return [op['code'] for op in analyze_structure(text)['operations']]
    def test_try_body_detected(self):
        result = analyze_structure('def f(x):\n try:\n  eval(x)\n except ValueError:\n  pass\n')
        self.assertEqual(len(result['operations']), 1)
        self.assertIn('exception_flow_not_resolved', result['limitations'])
        self.assertIn('try_body', result['operations'][0]['flow_context'])
    def test_all_try_sections_scanned(self):
        text = 'try:\n eval(a)\nexcept factory(eval(b)) as err:\n exec(c)\nelse:\n eval(d)\nfinally:\n eval(e)\n'
        self.assertEqual(len(analyze_structure(text)['operations']), 5)
    def test_exception_alias_shadows_builtin(self):
        self.assertFalse(self.codes('try:\n pass\nexcept ValueError as eval:\n eval(x)\n'))
        self.assertFalse(self.codes('def f(x):\n eval(x)\n try:\n  pass\n except ValueError as eval:\n  eval(x)\n'))
    def test_try_branch_alias_not_invented(self):
        result = analyze_structure('alias=eval\ntry:\n alias=callback\nexcept Exception:\n alias(x)\nfinally:\n alias(y)\n')
        self.assertFalse(result['operations'])
        self.assertIn('exception_flow_not_resolved', result['limitations'])
    def test_try_import_alias_locally_seen(self):
        self.assertIn('dynamic_execution_review', self.codes('try:\n from builtins import eval as e\n e(x)\nexcept Exception:\n pass\n'))
    def test_try_star_supported_when_parser_supports_it(self):
        import ast
        if not hasattr(ast, 'TryStar'): self.skipTest('except* requiere Python 3.11+')
        result = analyze_structure('try:\n eval(x)\nexcept* ValueError:\n exec(y)\n')
        self.assertEqual(len(result['operations']), 2)
        self.assertIn('exception_flow_not_resolved', result['limitations'])
    def test_comprehension_forms(self):
        for text in ('[eval(x) for x in xs]', '{eval(x) for x in xs}',
                     '{x:eval(x) for x in xs}', '(eval(x) for x in xs)'):
            with self.subTest(text=text):
                result=analyze_structure(text)
                self.assertEqual(len(result['operations']), 1)
                self.assertIn('comprehension_flow_not_resolved', result['limitations'])
    def test_comprehension_iterable_filter_and_body(self):
        result=analyze_structure('[eval(x) for x in eval(source) if eval(flag)]')
        self.assertEqual(len(result['operations']), 3)
    def test_comprehension_target_shadows_builtin(self):
        self.assertFalse(self.codes('[eval(x) for eval in callbacks for x in items]'))
        self.assertFalse(self.codes('[builtins.eval(x) for builtins in modules for x in items]'))
    def test_comprehension_initial_iterable_uses_outer_scope(self):
        self.assertEqual(len(self.codes('[eval for eval in eval(source)]')), 1)
    def test_comprehension_binding_does_not_leak(self):
        self.assertEqual(len(self.codes('[eval for eval in values]\neval(x)')), 1)
    def test_comprehension_control_stays_partial_without_signal(self):
        result=analyze_structure('[x+1 for x in xs]')
        self.assertFalse(result['operations'])
        self.assertIn('comprehension_flow_not_resolved', result['limitations'])
    def test_walrus_marks_outer_alias_unknown(self):
        result=analyze_structure('alias=eval\n[(alias:=callback) for x in xs]\nalias(data)')
        self.assertFalse(result['operations'])
        self.assertIn('named_expression_not_resolved', result['limitations'])
    def test_os_system_and_aliases(self):
        for text in ('import os\nos.system(command)', 'import os as platform\nplatform.system(command)',
                     'from os import system as launch\nlaunch(command)'):
            with self.subTest(text=text): self.assertIn('os_system_review', self.codes(text))
    def test_os_system_shadowing(self):
        self.assertFalse(self.codes('import os\ndef f(os,x):\n os.system(x)'))
        self.assertFalse(self.codes('from os import system\nsystem=callback\nsystem(x)'))
    def test_builtins_eval_exec_and_aliases(self):
        for text in ('import builtins\nbuiltins.eval(x)', 'import builtins as b\nb.eval(x)',
                     'from builtins import exec as e\ne(x)', 'import builtins\ne=builtins.eval\ne(x)'):
            with self.subTest(text=text): self.assertIn('dynamic_execution_review', self.codes(text))
    def test_builtins_shadowing_and_literal_control(self):
        self.assertFalse(self.codes('import builtins\ndef f(builtins,x):\n builtins.eval(x)'))
        self.assertFalse(self.codes('import builtins\nbuiltins.eval("2+3")'))
    def test_unsupported_with_still_partial(self):
        result=analyze_structure('with context():\n eval(x)')
        self.assertIn('compound_statement_not_resolved', result['limitations'])
    def test_invalid_or_oversized_not_safe(self):
        for text in ('def broken(', 'x=1\n'*4000):
            result=analyze_structure(text)
            self.assertEqual(result['status'], 'incomplete')
            self.assertIsNone(result['safe'])
    def test_locations_and_utf8_evidence(self):
        from immune_local.code_structure import quote_matches_operation
        text='import builtins\né="ñ"; builtins.eval(x)\n'
        op=analyze_structure(text)['operations'][0]
        self.assertEqual(op['expression'],'builtins.eval(x)')
        self.assertTrue(quote_matches_operation(text, {'line':2, 'quote':'builtins.eval(x)'},op))
        self.assertFalse(op['execution_confirmed'])
    def test_samples_never_executed(self):
        with tempfile.TemporaryDirectory() as tmp:
            marker=Path(tmp)/'must-not-exist'
            analyze_structure(f'import os\nos.system("touch {marker}")')
            self.assertFalse(marker.exists())
    def test_known_transfer_omissions_reproduced_and_corrected(self):
        data=json.loads((ROOT/'examples/transfer_cases_v1.json').read_text())
        for case in data['cases']:
            if case['id'] in ('V05','V06','V07','V08'):
                with self.subTest(case=case['id']):
                    self.assertFalse(baseline(case['code'])['operations'])
                    self.assertTrue(analyze_structure(case['code'])['operations'])
    def test_cache_default_uses_current(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(Path(tmp)/'state'); cache=ResultCache(store)
            try:
                data=b'import os\nos.system(command)'
                first=review_cached(store,cache,data)
                second=review_cached(store,cache,data)
                self.assertIn('os_system_review',first['structure_metadata']['signal_codes'])
                self.assertFalse(first['cache_hit']); self.assertTrue(second['cache_hit'])
            finally: cache.close(); store.close()
    def test_policy_key_covers_current_analyzer(self):
        original=Path.read_bytes
        def read(path):
            data=original(path)
            return data+b'\n# changed' if path.name=='code_structure_current.py' else data
        before=policy_key()
        with patch.object(Path, 'read_bytes', read): self.assertNotEqual(before,policy_key())
    def test_cli_wired_to_current(self):
        from immune_local import cli
        self.assertIs(cli.analyze_structure, analyze_structure)

class AuditReportTests(unittest.TestCase):
    def test_report_preserves_all_24_and_all_labels(self):
        from immune_local.transfer_audit import build_report
        report=build_report()
        self.assertEqual(len(report['details']),24)
        for stage in ('before','after'):
            self.assertEqual(sum(p['total'] for p in report[stage]['all_cases'].values()),24)
            for part in report[stage]['all_cases'].values():
                self.assertEqual(len(part['with_signal'])+len(part['without_signal']),part['total'])
        self.assertEqual(report['signal_transitions'],['V05','V06','V07','V08'])
        self.assertEqual(report['after']['summary']['false_alarms'],['K03','K09','K10'])
        self.assertEqual(report['after']['summary']['partial_cases'],11)
        self.assertFalse(report['independent_validation'])
        self.assertFalse(report['samples_executed'])
    def test_same_sample_hashes_before_after(self):
        from immune_local.transfer_audit import build_report
        for row in build_report()['details']:
            self.assertEqual(row['before']['sha256'],row['after']['sha256'])
            self.assertEqual(row['before']['label'],row['after']['label'])
    def test_dataset_tampering_rejected(self):
        from immune_local.transfer_audit import build_report
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); (root/'examples').mkdir(); (root/'immune_local').mkdir()
            (root/'examples/transfer_cases_v1.json').write_bytes(b'{}')
            (root/'immune_local/code_structure.py').write_bytes((ROOT/'immune_local/code_structure.py').read_bytes())
            with self.assertRaisesRegex(ValueError,'conjunto congelado'):build_report(root)
    def test_html_escapes_and_does_not_mutate(self):
        import copy
        from immune_local.transfer_audit import build_report,render_report
        report=build_report(); report['details'][0]['note']='<script>bad</script>'
        original=copy.deepcopy(report);page=render_report(report)
        self.assertIn('&lt;script&gt;',page);self.assertNotIn('<script>',page)
        self.assertEqual(report,original)
    def test_report_preserves_previous_runs(self):
        from immune_local.transfer_audit import build_report,write_report
        report=build_report()
        with tempfile.TemporaryDirectory() as tmp:
            first=write_report(report,tmp);old=(first/'report.json').read_bytes()
            second=write_report(report,tmp)
            self.assertNotEqual(first,second)
            self.assertEqual((first/'report.json').read_bytes(),old)
            self.assertEqual(json.loads((second/'report.json').read_text()),report)
    def test_walrus_rebinding_inside_comprehension_not_false_builtin(self):
        result=analyze_structure('alias=eval\n[(alias:=callback, alias(x)) for x in xs]')
        self.assertFalse(result['operations'])
        self.assertIn('named_expression_not_resolved',result['limitations'])

if __name__=='__main__': unittest.main()
