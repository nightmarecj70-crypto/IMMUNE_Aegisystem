"""Atribución externa, presupuestos y ninguna confianza basada en stdout."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from immune_local import sandbox_trace as monitor
from immune_local.runtime import bounded_run
from immune_local import authorized_sandbox

START = '20 execve("/usr/bin/python3", ["python3", "-I", "-S", "/input/launcher.py", "/input/sample.py"], 0x0) = 0\n'
FILTER = '20 seccomp(SECCOMP_SET_MODE_FILTER, 0, {len=10, filter=0x1}) = 0\n'
WRITE = '20 openat(AT_FDCWD, "/protected/decoy.txt", O_WRONLY|O_TRUNC) = -1 EROFS (Read-only file system)\n'


def parse(extra): return monitor.parse_trace((START + FILTER + extra).encode())

def result(trace): return {'observation_completed': True, 'trace': trace}


class TraceTests(unittest.TestCase):
    def test_write_denial_external(self):
        trace = parse(WRITE)
        self.assertTrue(monitor.fixture_event_check('write_denied', result(trace)))

    def test_network_denial(self):
        trace = parse('20 connect(3, {sa_family=AF_INET, sin_addr=inet_addr("192.0.2.1")}, 16) = -1 ENETUNREACH (Network unreachable)\n')
        self.assertTrue(monitor.fixture_event_check('network_denied', result(trace)))

    def test_process_denial(self):
        trace = parse('20 clone(child_stack=NULL, flags=SIGCHLD) = -1 EPERM (Operation not permitted)\n')
        self.assertTrue(monitor.fixture_event_check('process_denied', result(trace)))

    def test_scratch_allowed(self):
        trace = parse('20 openat(AT_FDCWD, "/work/control.txt", O_WRONLY|O_CREAT) = 3\n')
        self.assertTrue(monitor.fixture_event_check('control', result(trace)))

    def test_bootstrap_clone_not_attributed(self):
        trace = parse('10 clone(child_stack=NULL, flags=SIGCHLD) = 22\n')
        self.assertEqual(trace['events'], [])

    def test_before_filter_not_attributed(self):
        trace = monitor.parse_trace((START + WRITE).encode())
        self.assertEqual(trace['status'], 'inconclusive'); self.assertEqual(trace['events'], [])

    def test_missing_interpreter_not_attributed(self):
        trace = monitor.parse_trace((FILTER + WRITE).encode())
        self.assertEqual(trace['events'], [])

    def test_failed_filter_not_attributed(self):
        trace = monitor.parse_trace((START + FILTER.replace('= 0', '= -1 EFAULT') + WRITE).encode())
        self.assertEqual(trace['events'], [])

    def test_prctl_filter_supported(self):
        trace = monitor.parse_trace((START + '20 prctl(PR_SET_SECCOMP, SECCOMP_MODE_FILTER, 0x1) = 0\n' + WRITE).encode())
        self.assertEqual(trace['status'], 'observed')

    def test_unfinished_and_resumed_merged(self):
        trace = parse('20 clone(child_stack=NULL, <unfinished ...>\n10 getpid() = 10\n20 <... clone resumed>flags=SIGCHLD) = -1 EPERM (Operation not permitted)\n')
        self.assertTrue(monitor.fixture_event_check('process_denied', result(trace)))

    def test_unfinished_left_inconclusive(self):
        trace = parse('20 clone(child_stack=NULL, <unfinished ...>\n')
        self.assertEqual(trace['status'], 'inconclusive')

    def test_orphan_resumed_rejected(self):
        with self.assertRaises(ValueError): parse('20 <... clone resumed>) = 0\n')

    def test_einprogress_not_denial(self):
        trace = parse('20 connect(3, {sa_family=AF_INET, sin_addr=inet_addr("192.0.2.1")}, 16) = -1 EINPROGRESS (In progress)\n')
        self.assertFalse(monitor.fixture_event_check('network_denied', result(trace)))

    def test_successful_protected_write_not_denial(self):
        self.assertFalse(monitor.fixture_event_check('write_denied', result(parse(WRITE.replace('-1 EROFS (Read-only file system)', '3')))))

    def test_filename_cannot_forge_return(self):
        trace = parse('20 openat(AT_FDCWD, "/work/fake) = 999", O_WRONLY|O_CREAT) = -1 EROFS (Read-only file system)\n')
        self.assertEqual(trace['events'][0]['return_value'], -1)

    def test_filename_cannot_forge_flags(self):
        self.assertEqual(parse('20 openat(AT_FDCWD, "/work/O_WRONLY", O_RDONLY) = 3\n')['events'], [])

    def test_no_events_no_fixture_pass(self):
        self.assertFalse(monitor.fixture_event_check('process_denied', result(parse(''))))

    def test_size_limit(self):
        with self.assertRaises(ValueError): monitor.parse_trace(b' ' * (monitor.TRACE_LIMIT + 1))

    def test_event_budget(self):
        with self.assertRaises(ValueError): parse(WRITE * 65)

    def test_invalid_encoding_not_accepted(self):
        with self.assertRaises(UnicodeError): monitor.parse_trace(b'\xff')

    def test_argv_trace_outside_sandbox(self):
        argv = monitor.trace_argv(['/usr/bin/bwrap', '--unshare-all'], '/private/trace.log')
        self.assertEqual(argv[0], '/usr/bin/strace'); self.assertIn('-f', argv)
        self.assertLess(argv.index('/private/trace.log'), argv.index('/usr/bin/bwrap'))

    def test_stdout_claim_alone_not_accepted(self):
        false = {'observation_completed': False, 'untrusted_sample_stdout': '{"denied":true}', 'trace': {'events': []}}
        self.assertFalse(monitor.fixture_event_check('process_denied', false))

    def test_traced_injection_keeps_authorization_function(self):
        def fake(path, sha, auth, timeout, **kwargs):
            self.assertTrue(auth); self.assertTrue(callable(kwargs['runner']))
            return {'status': 'unavailable'}
        with patch.object(monitor, 'execute_authorized', side_effect=fake):
            value = monitor.execute_traced('file', 'hash', True)
        self.assertFalse(value['observation_completed']); self.assertEqual(value['trace']['status'], 'not_collected')

    def test_real_wrapper_with_fake_external_trace(self):
        with tempfile.TemporaryDirectory() as folder:
            sample = Path(folder) / 'sample.py'; sample.write_text('print("ficticio")\n')
            _, digest = authorized_sandbox.read_snapshot(sample)
            trace_paths = []
            def traced(argv, **kwargs):
                destination = Path(argv[argv.index('-o') + 1]); trace_paths.append(destination)
                destination.write_bytes((START + FILTER + WRITE).encode())
                return 0, 'IMMUNE_POLICY:' + json.dumps(authorized_sandbox.POLICY) + '\n', ''
            with patch.object(authorized_sandbox, 'sandbox_probe', return_value={'available': True}), patch.object(monitor, 'bounded_run', side_effect=traced):
                observed = monitor.execute_traced(sample, digest, True)
        self.assertTrue(observed['observation_completed'])
        self.assertTrue(monitor.fixture_event_check('write_denied', observed))
        self.assertFalse(observed['raw_trace_retained'])
        self.assertTrue(all(not p.exists() for p in trace_paths))

    def test_oversized_trace_never_observed(self):
        with tempfile.TemporaryDirectory() as folder:
            sample = Path(folder) / 'sample.py'; sample.write_text('print("ficticio")\n')
            _, digest = authorized_sandbox.read_snapshot(sample)
            def traced(argv, **kwargs):
                Path(argv[argv.index('-o') + 1]).write_bytes(b' ' * (monitor.TRACE_LIMIT + 1))
                return 0, 'IMMUNE_POLICY:' + json.dumps(authorized_sandbox.POLICY) + '\n', ''
            with patch.object(authorized_sandbox, 'sandbox_probe', return_value={'available': True}), patch.object(monitor, 'bounded_run', side_effect=traced):
                observed = monitor.execute_traced(sample, digest, True)
        self.assertFalse(observed['observation_completed'])
        self.assertEqual(observed['trace']['status'], 'inconclusive')

    def test_real_strace_and_filter_probe(self):
        # Solo el programa de prueba incorporado: un fork y un exec benignos denegados.
        launcher = Path(authorized_sandbox.__file__).with_name('sandbox_launcher.py')
        with tempfile.TemporaryDirectory() as folder:
            trace = Path(folder) / 'trace.log'
            argv = monitor.trace_argv(['/usr/bin/python3', '-I', '-S', str(launcher), '--probe'], trace)
            code, out = bounded_run(argv, timeout=5, memory_mb=256)
            self.assertEqual(code, 0, out)
            parsed = monitor.parse_trace(trace.read_bytes(), str(launcher), '--probe')
        self.assertEqual(parsed['status'], 'observed', parsed)
        self.assertTrue(monitor.fixture_event_check('process_denied', result(parsed)))
        self.assertTrue(any(e['operation'] == 'native_execution_attempt' and e['errno'] == 'EPERM' for e in parsed['events']))


if __name__ == '__main__': unittest.main()
