"""No se ejecuta malware: perfiles doblados, lectura segura y filtro benigno real."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from immune_local import authorized_sandbox as sandbox
from immune_local.runtime import bounded_run


class SandboxTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.folder = Path(self.temp.name)
        self.addCleanup(self.temp.cleanup)
        self.path = self.folder / 'sample.py'; self.path.write_text('print("ficticio")\n')
        self.digest = hashlib.sha256(self.path.read_bytes()).hexdigest()

    def run_double(self, code=0, prefix=True):
        out = ('IMMUNE_POLICY:' + json.dumps(sandbox.POLICY) + '\n' if prefix else '') + 'ficticio\n'
        with patch.object(sandbox, 'sandbox_probe', return_value={'available': True}), patch.object(sandbox, 'bounded_run', return_value=(code, out, '')):
            return sandbox.execute_authorized(self.path, self.digest, True)

    def test_authorization_before_probe(self):
        with patch.object(sandbox, 'sandbox_probe') as probe:
            with self.assertRaises(ValueError): sandbox.execute_authorized(self.path, self.digest)
        probe.assert_not_called()

    def test_hash_mismatch_before_probe(self):
        with patch.object(sandbox, 'sandbox_probe') as probe:
            with self.assertRaises(ValueError): sandbox.execute_authorized(self.path, '0' * 64, True)
        probe.assert_not_called()

    def test_invalid_hash(self):
        with self.assertRaises(ValueError): sandbox.execute_authorized(self.path, 'bad', True)

    def test_timeout_budget(self):
        for timeout in (0, 9, True):
            with self.assertRaises(ValueError): sandbox.execute_authorized(self.path, self.digest, True, timeout)

    def test_snapshot_matches_bytes(self):
        raw, digest = sandbox.read_snapshot(self.path)
        self.assertEqual(raw, self.path.read_bytes()); self.assertEqual(digest, self.digest)

    def test_symlink_rejected(self):
        link = self.folder / 'link'; link.symlink_to(self.path)
        with self.assertRaises(ValueError): sandbox.read_snapshot(link)

    def test_parent_symlink_rejected(self):
        link = self.folder / 'parent'; link.symlink_to(self.folder, target_is_directory=True)
        with self.assertRaises(ValueError): sandbox.read_snapshot(link / self.path.name)

    def test_oversize_rejected(self):
        self.path.write_bytes(b'#' * 65537)
        with self.assertRaises(ValueError): sandbox.read_snapshot(self.path)

    def test_invalid_python_rejected(self):
        self.path.write_text('def bad(:')
        with self.assertRaises(SyntaxError): sandbox.read_snapshot(self.path)

    def test_fifo_rejected_without_blocking(self):
        import os
        fifo = self.folder / 'fifo'; os.mkfifo(fifo)
        with self.assertRaises(ValueError): sandbox.read_snapshot(fifo)

    def test_unavailable_never_executes(self):
        with patch.object(sandbox, 'sandbox_probe', return_value={'available': False, 'detail': 'blocked'}), patch.object(sandbox, 'bounded_run') as run:
            result = sandbox.execute_authorized(self.path, self.digest, True)
        run.assert_not_called(); self.assertEqual(result['status'], 'unavailable')
        self.assertFalse(result['snapshot_execution_attempted'])

    def test_completed_not_safe_or_trusted(self):
        result = self.run_double()
        self.assertEqual(result['status'], 'completed_unclassified')
        self.assertIsNone(result['safe']); self.assertFalse(result['trust_auto_added'])
        self.assertFalse(result['malware_confirmed']); self.assertFalse(result['original_executed'])

    def test_nonzero_never_completed(self):
        self.assertEqual(self.run_double(code=1)['status'], 'execution_error')

    def test_missing_policy_never_completed(self):
        self.assertEqual(self.run_double(prefix=False)['status'], 'execution_error')

    def test_false_policy_never_completed(self):
        with patch.object(sandbox, 'sandbox_probe', return_value={'available': True}), patch.object(sandbox, 'bounded_run', return_value=(0, 'IMMUNE_POLICY:{}\n', '')):
            result = sandbox.execute_authorized(self.path, self.digest, True)
        self.assertEqual(result['status'], 'execution_error')

    def test_timeout_not_success(self):
        with patch.object(sandbox, 'sandbox_probe', return_value={'available': True}), patch.object(sandbox, 'bounded_run', side_effect=TimeoutError):
            result = sandbox.execute_authorized(self.path, self.digest, True)
        self.assertEqual(result['status'], 'timeout')

    def test_output_limit_not_success(self):
        with patch.object(sandbox, 'sandbox_probe', return_value={'available': True}), patch.object(sandbox, 'bounded_run', side_effect=ValueError):
            result = sandbox.execute_authorized(self.path, self.digest, True)
        self.assertEqual(result['status'], 'incomplete')

    def test_profile_no_home_root_or_host_write_bind(self):
        argv = sandbox.build_argv('snapshot', 'launcher', 'decoy')
        self.assertNotIn('--bind', argv); self.assertNotIn('--share-net', argv)
        self.assertNotIn('/home', argv)
        self.assertTrue(all(argv[i+1] != '/' for i, token in enumerate(argv) if token == '--ro-bind'))
        self.assertEqual(argv.count('--size'), 2)
        self.assertEqual(argv.count('--remount-ro'), 2)
        for token in ('--unshare-net', '--cap-drop', '--new-session', '--clearenv'): self.assertIn(token, argv)

    def test_snapshot_ro_and_private_copy(self):
        def capture(argv, **kwargs):
            i = argv.index('/input/sample.py'); copied = Path(argv[i-1])
            self.assertNotEqual(copied, self.path)
            self.assertEqual(copied.read_bytes(), self.path.read_bytes())
            self.assertEqual(copied.stat().st_mode & 0o777, 0o400)
            self.assertEqual(kwargs['memory_mb'], 256)
            self.assertEqual(kwargs['output_limit'], 8192)
            return 0, 'IMMUNE_POLICY:' + json.dumps(sandbox.POLICY) + '\n', ''
        with patch.object(sandbox, 'sandbox_probe', return_value={'available': True}), patch.object(sandbox, 'bounded_run', side_effect=capture):
            self.assertEqual(sandbox.execute_authorized(self.path, self.digest, True)['status'], 'completed_unclassified')

    def test_changed_decoy_not_success(self):
        def capture(argv, **kwargs):
            decoy = Path(argv[argv.index('/protected/decoy.txt')-1])
            # El doble simula corrupción; solo cambia permisos de su archivo ficticio temporal.
            decoy.chmod(0o600); decoy.write_text('changed')
            return 0, 'IMMUNE_POLICY:' + json.dumps(sandbox.POLICY) + '\n', ''
        with patch.object(sandbox, 'sandbox_probe', return_value={'available': True}), patch.object(sandbox, 'bounded_run', side_effect=capture):
            self.assertEqual(sandbox.execute_authorized(self.path, self.digest, True)['status'], 'containment_failed')

    def test_real_filter_denies_single_fork(self):
        # Auxiliar benigno separado. No instala restricciones en el proceso de pruebas.
        import sys
        launcher = Path(sandbox.__file__).with_name('sandbox_launcher.py')
        code, out = bounded_run([sys.executable, str(launcher), '--probe'], timeout=3, memory_mb=128)
        self.assertEqual(code, 0, out); self.assertTrue(json.loads(out)['fork_denied'])
        self.assertTrue(json.loads(out)['exec_denied'])


if __name__ == '__main__': unittest.main()
