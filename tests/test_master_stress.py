"""Pruebas de límites y contabilidad; las muestras son texto ficticio."""
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from immune_local.batch_analysis import analyze_batch
from immune_local import batch_stress as stress

SCRIPT = Path(__file__).resolve().parents[1] / 'lab_batch_stress.py'


class StressTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp.name)
        self.addCleanup(self.temp.cleanup)

    def produce(self):
        paths, manifest = stress.create_repository(self.folder / 'source', 2, 2048)
        rows = self.folder / 'rows.jsonl'
        with rows.open('w') as out:
            summary = analyze_batch(paths, out, pause_seconds=0)
        return summary, rows, manifest

    def test_options_accept_defaults(self):
        stress.validate_options(16, 131072, 3, 90)

    def test_files_budget(self):
        for value in (0, 33, True):
            with self.assertRaises(ValueError): stress.validate_options(value, 1024, 1, 1)

    def test_bytes_budget(self):
        for value in (1023, 262145, 2048.0):
            with self.assertRaises(ValueError): stress.validate_options(1, value, 1, 1)

    def test_runs_budget(self):
        for value in (0, 6, True):
            with self.assertRaises(ValueError): stress.validate_options(1, 1024, value, 1)

    def test_timeout_budget(self):
        for value in (0, 301, '90'):
            with self.assertRaises(ValueError): stress.validate_options(1, 1024, 1, value)

    def test_repository_exact_sizes_and_reproducible_hashes(self):
        a, ma = stress.create_repository(self.folder / 'a', 5, 2048)
        b, mb = stress.create_repository(self.folder / 'b', 5, 2048)
        self.assertEqual(ma, mb)
        self.assertTrue(all(p.stat().st_size == 2048 for p in a + b))

    def test_repository_never_overwrites(self):
        stress.create_repository(self.folder / 'source', 1, 1024)
        with self.assertRaises(FileExistsError): stress.create_repository(self.folder / 'source', 1, 1024)

    def test_real_accounting(self):
        summary, rows, _ = self.produce()
        self.assertTrue(stress.check_run(summary, rows, 2))

    def test_incomplete_file_rejected(self):
        summary, rows, _ = self.produce()
        summary['files'][0]['status'] = 'incomplete'
        self.assertFalse(stress.check_run(summary, rows, 2))

    def test_wrong_total_rejected(self):
        summary, rows, _ = self.produce()
        summary['chunks'] += 1
        self.assertFalse(stress.check_run(summary, rows, 2))

    def test_missing_row_rejected(self):
        summary, rows, _ = self.produce()
        rows.write_bytes(rows.read_bytes().splitlines(keepends=True)[0])
        self.assertFalse(stress.check_run(summary, rows, 2))

    def test_duplicate_row_rejected(self):
        summary, rows, _ = self.produce()
        rows.write_bytes(rows.read_bytes() * 2)
        self.assertFalse(stress.check_run(summary, rows, 2))

    def test_unsafe_flags_rejected(self):
        summary, rows, _ = self.produce()
        summary['samples_executed'] = True
        self.assertFalse(stress.check_run(summary, rows, 2))

    def test_bounded_summary_read(self):
        p = self.folder / 'x'; p.write_bytes(b' ' * 65537)
        with self.assertRaises(ValueError): stress.read_summary(p)

    def test_timeout_not_success(self):
        with patch.object(stress, 'bounded_run', side_effect=TimeoutError):
            result = stress.run_stress(self.folder, SCRIPT, 1, 1024, 1, 1)
        self.assertEqual(result['status'], 'incomplete')
        self.assertEqual(result['reason'], 'TimeoutError')

    def test_exit_zero_without_results_not_success(self):
        with patch.object(stress, 'bounded_run', return_value=(0, '')):
            result = stress.run_stress(self.folder, SCRIPT, 1, 1024, 1, 1)
        self.assertEqual(result['status'], 'incomplete')

    def test_nonzero_exit_with_full_results_not_success(self):
        def fake(*args, **kwargs):
            stress.worker(self.folder); return 1, ''
        with patch.object(stress, 'bounded_run', side_effect=fake):
            result = stress.run_stress(self.folder, SCRIPT, 1, 1024, 1, 1)
        self.assertEqual(result['status'], 'incomplete')

    def test_source_changed_not_success(self):
        def fake(*args, **kwargs):
            stress.worker(self.folder)
            (self.folder / 'source/module_00.py').write_text('# changed\n')
            return 0, ''
        with patch.object(stress, 'bounded_run', side_effect=fake):
            result = stress.run_stress(self.folder, SCRIPT, 1, 1024, 1, 1)
        self.assertFalse(result['source_unchanged'])
        self.assertEqual(result['status'], 'incomplete')

    def test_real_auxiliary_two_runs(self):
        result = stress.run_stress(self.folder, SCRIPT, 2, 2048, 2, 10)
        self.assertEqual(result['status'], 'completed', result)
        self.assertEqual(len(result['runs']), 2)
        self.assertTrue(result['source_unchanged'])
        self.assertFalse(result['ram_measured'])
        self.assertFalse(result['samples_executed'])
        self.assertNotIn('return eval', json.dumps(result))
        self.assertTrue(all(r['accounting_valid'] for r in result['runs']))

    def test_requested_limits_sent_to_runner(self):
        with patch.object(stress, 'bounded_run', return_value=(0, '')) as mocked:
            stress.run_stress(self.folder, SCRIPT, 1, 1024, 1, 7)
        self.assertEqual(mocked.call_args.kwargs['timeout'], 7)
        self.assertEqual(mocked.call_args.kwargs['memory_mb'], 512)
        self.assertEqual(mocked.call_args.kwargs['output_limit'], 8192)


if __name__ == '__main__': unittest.main()
