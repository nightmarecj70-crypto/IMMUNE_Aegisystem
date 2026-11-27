"""Regresión del intérprete: mismo ejecutable que el sandbox real."""
import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch

class InterpreterTests(unittest.TestCase):
    def test_probe_uses_system_python(self):
        # Traza ficticia: no acredita ejecución real de strace.
        path=Path(__file__).with_name('test_master_sandbox_trace.py')
        spec=importlib.util.spec_from_file_location('trace_regression',path)
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        seen=[]
        def runner(argv, **kwargs):
            command=argv[argv.index('--')+1:];seen.append(command)
            self.assertEqual(command[0],'/usr/bin/python3')
            trace=('20 execve("/usr/bin/python3", ["python3", "-I", "-S", '
                   +json.dumps(command[3])+', "--probe"], 0x0) = 0\n'+module.FILTER
                   +'20 clone(child_stack=NULL, flags=SIGCHLD) = -1 EPERM (Operation not permitted)\n'
                   +'20 execve("/usr/bin/true", ["true"], 0x0) = -1 EPERM (Operation not permitted)\n')
            Path(argv[argv.index('-o')+1]).write_text(trace)
            return 0,''
        with patch.object(module,'bounded_run',side_effect=runner):
            module.TraceTests('test_real_strace_and_filter_probe').test_real_strace_and_filter_probe()
        self.assertEqual(len(seen),1)

if __name__=='__main__':unittest.main()
