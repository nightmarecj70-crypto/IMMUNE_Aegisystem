"""Regresiones del informe con dobles explícitos, sin ejecutar ClamAV real."""
import hashlib
import contextlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from immune_local.clamav import ClamAVScanner, ScanResult
from immune_local import clamav_validation as validation
from lab_clamav_validation import main

class RecordingJournal:
    def __init__(self): self.events = []
    def append(self, kind, data): self.events.append((kind, data))

class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.journal = RecordingJournal()
    def runner(self, args, data, timeout):
        self.calls.append((args, data, timeout))
        if args[-1] == '--version': return 0, 'ClamAV 1.0.0/123/test', ''
        if data == validation.EICAR: return 1, 'stdin: Win.Test.EICAR_HDB-1 FOUND\n', ''
        return 0, 'stdin: OK\n', ''
    def evaluate(self, runner=None):
        return validation.evaluate(ClamAVScanner(runner=runner or self.runner),
                                   self.journal, measurement='injected_test_double')
    def test_eicar_fixture_known_bytes(self):
        self.assertEqual(len(validation.EICAR), 68)
        self.assertEqual(hashlib.sha256(validation.EICAR).hexdigest(),
                         '275a021bbfb6489e54d471899f7db9d1663fc695ec2fe2a2c4538aabf651fd0f')
    def test_both_expected_required_and_audit_order(self):
        report = self.evaluate()
        self.assertEqual(report['status'], 'passed')
        self.assertEqual([k for k, _ in self.journal.events], [
            'evaluation_started', 'scan_attempt', 'scan_result',
            'scan_attempt', 'scan_result', 'evaluation_finished'])
        self.assertEqual(report['measurement'], 'injected_test_double')
        for name in ('samples_executed', 'active_rules_changed', 'protection_certified'):
            self.assertFalse(report[name])
    def test_adapter_uses_official_only_and_no_removal(self):
        self.evaluate()
        for args, data, timeout in self.calls:
            self.assertEqual(args[0], '/usr/bin/clamscan')
            self.assertFalse(any(a.startswith(('--remove', '--move', '--copy')) for a in args))
            if args[-1] == '-':
                self.assertIn('--official-db-only=yes', args)
                self.assertIn('--fail-if-cvd-older-than=7', args)
                self.assertIn(data, (validation.CONTROL, validation.EICAR))
        self.assertEqual(len(self.calls), 4)
    def test_missing_engine_is_unavailable_not_skipped(self):
        def missing(*args): raise FileNotFoundError('clamscan')
        report = self.evaluate(missing)
        self.assertEqual(report['status'], 'unavailable')
        self.assertEqual(len(report['cases']), 2)
    def test_timeout_is_inconclusive(self):
        def slow(*args): raise subprocess.TimeoutExpired('/usr/bin/clamscan', 60)
        self.assertEqual(self.evaluate(slow)['status'], 'inconclusive')
    def test_database_failure_is_not_clean(self):
        def failed(args, data, timeout):
            if args[-1] == '--version': return self.runner(args, data, timeout)
            return 2, '', 'ERROR: database missing or too old'
        self.assertEqual(self.evaluate(failed)['status'], 'inconclusive')
    def test_eicar_miss_fails(self):
        def miss(args, data, timeout):
            return self.runner(args, data, timeout) if args[-1] == '--version' else (0, 'stdin: OK', '')
        self.assertEqual(self.evaluate(miss)['status'], 'failed')
    def test_control_false_alarm_fails(self):
        def false_alarm(args, data, timeout):
            return self.runner(args, data, timeout) if args[-1] == '--version' else (1, 'stdin: Eicar-Test-Signature FOUND', '')
        self.assertEqual(self.evaluate(false_alarm)['status'], 'failed')
    def test_unrelated_eicar_signature_does_not_pass(self):
        def unrelated(args, data, timeout):
            if data == validation.EICAR: return 1, 'stdin: Other.Signature FOUND', ''
            return self.runner(args, data, timeout)
        self.assertEqual(self.evaluate(unrelated)['status'], 'failed')
    def test_heuristics_are_inconclusive(self):
        def heuristic(args, data, timeout):
            if data == validation.EICAR: return 1, 'stdin: Heuristics.Limits.Exceeded FOUND', ''
            return self.runner(args, data, timeout)
        self.assertEqual(self.evaluate(heuristic)['status'], 'inconclusive')
    def test_version_change_is_inconclusive(self):
        counter = 0
        def updated(args, data, timeout):
            nonlocal counter
            if args[-1] == '--version':
                counter += 1
                return 0, f'ClamAV 1.0.0/{counter}/test', ''
            return self.runner(args, data, timeout)
        with patch.object(validation.time, 'sleep'):
            report = self.evaluate(updated)
        self.assertEqual(report['status'], 'inconclusive')
        self.assertEqual(report['attempt_count'], 2)
    def test_metadata_change_is_inconclusive(self):
        with patch.object(validation, 'database_snapshot', side_effect=[{'files': [1]}, {'files': [2]}, {'files': [2]}, {'files': [3]}]):
            self.assertEqual(self.evaluate()['status'], 'inconclusive')
    def test_wrong_hash_or_unknown_status_rejected(self):
        value = ScanResult('no_match', '0' * 64, version='ClamAV test').to_dict()
        self.assertEqual(validation.case_verdict('control', value)[0], 'error')
        value.update(sha256=hashlib.sha256(validation.CONTROL).hexdigest(), status='clean')
        self.assertEqual(validation.case_verdict('control', value)[0], 'error')
    def test_missing_case_cannot_pass(self):
        self.assertEqual(validation.summarize([]), 'inconclusive')
    def test_failed_initial_audit_prevents_scan(self):
        with patch.object(self.journal, 'append', side_effect=OSError('disk full')):
            with self.assertRaises(OSError): self.evaluate()
        self.assertEqual(self.calls, [])
    def test_failed_result_audit_stops_next_scan(self):
        def event(kind, data):
            if kind == 'scan_result': raise OSError('disk full')
        with patch.object(self.journal, 'append', side_effect=event):
            with self.assertRaises(OSError): self.evaluate()
        self.assertEqual(len(self.calls), 2)
    def test_html_escapes_engine_text(self):
        report = self.evaluate()
        report['cases'][0]['scan']['detail'] = '<script>alert(1)</script>'
        page = validation.render_report(report)
        self.assertNotIn('<script>', page)
        self.assertIn('&lt;script&gt;', page)
    def test_report_files_and_journal_persist_without_sample(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(validation, 'ClamAVScanner', return_value=ClamAVScanner(self.runner)):
                report, folder = validation.run_validation(tmp)
            self.assertEqual(report['status'], 'passed')
            saved = json.loads((folder / 'report.json').read_text())
            self.assertEqual(saved['audit_sha256'], hashlib.sha256((folder / 'audit.jsonl').read_bytes()).hexdigest())
            self.assertEqual({f.name for f in folder.iterdir()}, {'report.json', 'report.html', 'audit.jsonl'})
            self.assertEqual(folder.stat().st_mode & 0o777, 0o700)
            for path in folder.iterdir():
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                self.assertNotIn(validation.EICAR, path.read_bytes())
    def test_journal_rejects_symlink_and_report_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / 'real'; target.write_text('intact')
            link = Path(tmp) / 'audit'; link.symlink_to(target)
            with self.assertRaises(OSError): validation.Journal(link).append('test', {})
            with self.assertRaises(FileExistsError): validation.write_private(target, 'overwrite')
            self.assertEqual(target.read_text(), 'intact')
    def test_cli_requires_run_and_returns_distinct_codes(self):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()), patch('lab_clamav_validation.run_validation') as run:
            with self.assertRaises(SystemExit) as caught: main([])
            self.assertEqual(caught.exception.code, 2)
            run.assert_not_called()
            for status, expected in [('passed', 0), ('failed', 1), ('unavailable', 2), ('inconclusive', 2)]:
                run.return_value = ({'status': status, 'cases': []}, Path('/tmp/test-report'))
                self.assertEqual(main(['--run']), expected)
            run.side_effect = OSError('disk full')
            self.assertEqual(main(['--run']), 2)

if __name__ == '__main__': unittest.main()
