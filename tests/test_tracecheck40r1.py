"""Dobles del lanzador: no ejecutar muestras ni alterar servicios."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import lab_tracecheck40r1 as lab

class LauncherTests(unittest.TestCase):
    def test_plan_does_not_execute(self):
        with patch.object(lab, 'component') as runner, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(lab.main([]), 0)
            runner.assert_not_called()

    def test_root_refused_before_audit(self):
        with patch.object(lab.os, 'geteuid', return_value=0), patch.object(lab.candidate40, 'audit') as audit, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(lab.main(['--run']), 1)
            audit.assert_not_called()

    def test_failure_is_saved_without_retry(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.object(lab, 'ROOT', Path(temp)), patch.object(lab.os, 'geteuid', return_value=1000), patch.object(lab.candidate40, 'audit', return_value={'status':'candidate_integrity_verified_commercial_blocked'}), patch.object(lab, 'component', return_value={'status':'failed'}) as runner, contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(lab.main(['--run']), 1)
                runner.assert_called_once()
            report = json.loads(next(Path(temp).glob('reports/*/report.json')).read_text())
            self.assertFalse(report['historical_failure_resolved'])
            self.assertEqual(report['result']['status'], 'failed')

    def test_integrity_failure_prevents_execution(self):
        with patch.object(lab.os, 'geteuid', return_value=1000), patch.object(lab.candidate40, 'audit', return_value={'status':'blocked'}), patch.object(lab, 'component') as runner, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(lab.main(['--run']), 1)
            runner.assert_not_called()
