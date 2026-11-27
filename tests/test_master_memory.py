"""Mediciones reales del propio auxiliar y rechazo de pruebas incompletas."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from immune_local import batch_memory as memory

SCRIPT = Path(__file__).resolve().parents[1] / 'lab_batch_memory.py'


def fixtures():
    def snap(n, peak):
        return {'after_runs': n, 'process_lifetime_peak_rss_kib': peak,
                'process_lifetime_peak_rss_mib': round(peak / 1024, 4),
                'address_space_soft_bytes': 128 * 1048576, 'address_space_hard_bytes': 128 * 1048576}
    return {'method': 'linux_getrusage_self_ru_maxrss', 'unit': 'KiB on Linux',
            'snapshots': [snap(0, 20000), snap(1, 22000)]}


class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.folder = Path(self.temp.name)
        self.addCleanup(self.temp.cleanup)

    def test_real_snapshot_positive(self):
        snapshot = memory.memory_snapshot()
        self.assertGreater(snapshot['process_lifetime_peak_rss_kib'], 0)

    def test_linux_unit_required(self):
        with patch.object(memory.sys, 'platform', 'darwin'):
            with self.assertRaises(ValueError): memory.memory_snapshot()

    def test_conversion_from_kib(self):
        with patch.object(memory.resource, 'getrusage') as get:
            get.return_value.ru_maxrss = 20480
            self.assertEqual(memory.memory_snapshot()['process_lifetime_peak_rss_mib'], 20)

    def test_missing_rss_not_zero(self):
        with patch.object(memory.resource, 'getrusage') as get:
            get.return_value.ru_maxrss = 0
            with self.assertRaises(ValueError): memory.memory_snapshot()

    def test_valid_measurements(self):
        self.assertTrue(memory.valid_measurements(fixtures(), 128, 1))

    def test_wrong_limit_rejected(self):
        data = fixtures(); data['snapshots'][1]['address_space_hard_bytes'] = 256 * 1048576
        self.assertFalse(memory.valid_measurements(data, 128, 1))

    def test_missing_snapshot_rejected(self):
        data = fixtures(); data['snapshots'].pop()
        self.assertFalse(memory.valid_measurements(data, 128, 1))

    def test_zero_rss_rejected(self):
        data = fixtures(); data['snapshots'][1]['process_lifetime_peak_rss_kib'] = 0
        self.assertFalse(memory.valid_measurements(data, 128, 1))

    def test_decreasing_highwater_rejected(self):
        data = fixtures(); data['snapshots'][1]['process_lifetime_peak_rss_kib'] = 19000
        self.assertFalse(memory.valid_measurements(data, 128, 1))

    def test_wrong_mib_rejected(self):
        data = fixtures(); data['snapshots'][1]['process_lifetime_peak_rss_mib'] = 0
        self.assertFalse(memory.valid_measurements(data, 128, 1))

    def test_wrong_units_rejected(self):
        data = fixtures(); data['unit'] = 'bytes'
        self.assertFalse(memory.valid_measurements(data, 128, 1))

    def test_malformed_snapshot_rejected(self):
        data = fixtures(); data['snapshots'][0] = 'bad'
        self.assertFalse(memory.valid_measurements(data, 128, 1))

    def test_bad_budget_before_source_generation(self):
        with self.assertRaises(ValueError): memory.measure_profile(self.folder, SCRIPT, 64)
        self.assertFalse((self.folder / 'source').exists())

    def test_runner_receives_limit(self):
        with patch.object(memory, 'bounded_run', return_value=(0, '')) as run:
            result = memory.measure_profile(self.folder, SCRIPT, 128, 1, 1024, 1, 5)
        self.assertEqual(run.call_args.kwargs['memory_mb'], 128)
        self.assertEqual(run.call_args.kwargs['timeout'], 5)
        self.assertFalse(result['ram_measured'])
        self.assertEqual(result['status'], 'incomplete')

    def test_timeout_never_completed(self):
        with patch.object(memory, 'bounded_run', side_effect=TimeoutError):
            result = memory.measure_profile(self.folder, SCRIPT, 128, 1, 1024, 1, 1)
        self.assertEqual(result['reason'], 'TimeoutError')
        self.assertFalse(result['memory_limit_verified'])

    def test_missing_measurement_even_full_accounting_rejected(self):
        def fake(*args, **kwargs):
            memory.memory_worker(self.folder)
            (self.folder / 'memory.json').unlink()
            return 0, ''
        with patch.object(memory, 'bounded_run', side_effect=fake):
            result = memory.measure_profile(self.folder, SCRIPT, 128, 1, 1024, 1, 5)
        self.assertEqual(result['status'], 'incomplete')
        self.assertFalse(result['ram_measured'])

    def test_real_profiles_complete_and_limit_verified(self):
        report = memory.evaluate_memory(self.folder, SCRIPT, 2, 2048, 2, 10)
        self.assertEqual(report['status'], 'completed', report)
        self.assertTrue(report['ram_measured'])
        for result in report['profiles']:
            self.assertTrue(result['memory_limit_verified'])
            self.assertTrue(result['source_unchanged'])
            self.assertEqual(len(result['measurements']['snapshots']), 3)
            self.assertGreater(result['worker_peak_rss_mib'], 0)
        self.assertFalse(report['slm_run'])
        self.assertFalse(report['whole_system_ram_measured'])
        self.assertNotIn('return eval', json.dumps(report))

    def test_partial_profile_keeps_whole_report_incomplete(self):
        fake = {'status': 'incomplete', 'ram_measured': False}
        with patch.object(memory, 'measure_profile', return_value=fake) as runner:
            report = memory.evaluate_memory(self.folder, SCRIPT, 1, 1024, 1, 1)
        self.assertEqual(runner.call_count, 2)
        self.assertEqual(report['status'], 'incomplete')
        self.assertFalse(report['ram_measured'])


if __name__ == '__main__': unittest.main()
