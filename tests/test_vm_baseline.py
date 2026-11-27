"""Contratos del informe: integridad, exclusiones y ausencia de ejecución."""
import copy
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
import lab_vm_baseline as lab
from immune_local.coverage_eval import evaluate

class VMBaselineTests(unittest.TestCase):
    def test_analyzer_snapshot_verified(self):
        self.assertEqual(set(lab.verify_frozen()), set(lab.FROZEN_FILES))

    def test_tampering_stops_before_evaluation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in (*lab.FROZEN_FILES, 'examples/step8_manifest.json'):
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(lab.ROOT / name, target)
            (root / lab.FROZEN_FILES[0]).write_text('# cambiado')
            with patch.object(lab, 'evaluate') as evaluator:
                with self.assertRaisesRegex(ValueError, 'Referencia modificada'):
                    lab.build_report(root)
                evaluator.assert_not_called()

    def test_new_samples_not_duplicates_of_old(self):
        old = json.loads((lab.ROOT/'examples/coverage_cases_v1.json').read_text())
        new = json.loads((lab.ROOT/'examples/transfer_cases_v1.json').read_text())
        self.assertFalse({x['code'] for x in old['cases']} & {x['code'] for x in new['cases']})
        self.assertEqual(len({x['code'] for x in new['cases']}), 24)

    def test_partial_and_ambiguous_not_lost(self):
        rows = [dict(id='P',label='review',signal=False,partial=True),
                dict(id='B',label='control',signal=True,partial=True),
                dict(id='A',label='ambiguous',signal=True,partial=False)]
        result = lab.signal_accounting(rows)
        self.assertEqual(result['review']['without_signal'], ['P'])
        self.assertEqual(result['control']['with_signal'], ['B'])
        self.assertEqual(result['ambiguous']['total'], 1)

    def test_partition_includes_every_case(self):
        for group in lab.build_report()['groups'].values():
            accounting = group['all_labels_accounting']
            self.assertEqual(sum(v['total'] for v in accounting.values()), group['summary']['total'])
            for part in accounting.values():
                self.assertEqual(len(part['with_signal'])+len(part['without_signal']), part['total'])
                self.assertFalse(set(part['with_signal']) & set(part['without_signal']))

    def test_report_does_not_claim_vm_or_protection_pass(self):
        report = lab.build_report()
        for flag in ('protection_certified','independent_validation','analyzer_changed',
                     'slm_run','samples_executed','active_rules_changed','zero_day_confirmed'):
            self.assertIs(report[flag], False)
        self.assertEqual(report['next_activity'], 'benign_linux_vm_tests')

    def test_sample_with_side_effect_is_never_executed(self):
        with tempfile.TemporaryDirectory() as tmp:
            marker = Path(tmp)/'never-created'
            dataset = dict(dataset='no_execution',cases=[dict(id='X',label='ambiguous',
                code=f'open({str(marker)!r}, "w").write("no")',reason='Solo texto')])
            result = evaluate(dataset)
            self.assertFalse(marker.exists())
            self.assertFalse(result['samples_executed'])

    def test_html_escapes_labels_and_limitations(self):
        report = lab.build_report()
        report['limitation'] = '<script>alert(1)</script>'
        report['groups']['known']['details'][0]['label_reason'] = '<img src=x onerror=alert(1)>'
        output = lab.render_report(report)
        self.assertNotIn('<script>', output)
        self.assertNotIn('<img', output)
        self.assertIn('&lt;script&gt;', output)

    def test_runs_preserved_separately(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = lab.build_report()
            first = lab.write_report(report,Path(tmp))
            original = (first/'report.json').read_bytes()
            second = lab.write_report(report,Path(tmp))
            self.assertNotEqual(first,second)
            self.assertEqual((first/'report.json').read_bytes(), original)
            self.assertEqual(json.loads((second/'report.json').read_text()), report)

    def test_render_does_not_mutate_evidence(self):
        report = lab.build_report()
        original = copy.deepcopy(report)
        lab.render_report(report)
        self.assertEqual(report, original)

if __name__ == '__main__':
    unittest.main()
