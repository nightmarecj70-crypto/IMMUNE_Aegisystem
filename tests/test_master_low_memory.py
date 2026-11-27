"""Presupuestos y resultados incompletos: no ejecutar código de las muestras."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from immune_local.low_memory import parse_meminfo,vm_size_matches,valid_result,evaluate

MEM='MemTotal: 2000000 kB\nMemAvailable: 1000000 kB\nSwapTotal: 500000 kB\nSwapFree: 400000 kB\n'

def payload(budget=2048):
    return {'budget_mib':budget,'sqlite_checks_passed':True,'panel_reports_read':1,'panel_read_errors':0,
        'runs':[{'status':'completed','accounting_valid':True,'chunks':72} for _ in range(3)],
        'measurements':[{'phase':phase,'process_lifetime_peak_rss_kib':20000,
                         'process_lifetime_peak_rss_mib':round(20000/1024,4),
                         'address_space_soft_bytes':budget*1048576,'address_space_hard_bytes':budget*1048576}
                        for phase in ('startup','after_ast','after_sqlite','after_panel_reader')]}

class LowMemoryTests(unittest.TestCase):
    def test_meminfo_units(self):self.assertEqual(parse_meminfo(MEM)['MemTotal_mib'],round(2000000/1024,3))
    def test_missing_meminfo(self):
        with self.assertRaises(ValueError):parse_meminfo('MemTotal: 100 kB')
    def test_invalid_unit(self):
        with self.assertRaises(ValueError):parse_meminfo(MEM.replace('kB','MB'))
    def test_negative_counter(self):
        with self.assertRaises(ValueError):parse_meminfo(MEM.replace('1000000','-1'))
    def test_inconsistent_swap(self):
        with self.assertRaises(ValueError):parse_meminfo(MEM.replace('400000','600000'))
    def test_vm_match(self):self.assertTrue(vm_size_matches(parse_meminfo(MEM),2048))
    def test_vm_mismatch(self):self.assertFalse(vm_size_matches(parse_meminfo(MEM),4096))
    def test_invalid_vm_profile(self):
        with self.assertRaises(ValueError):vm_size_matches(parse_meminfo(MEM),1024)
    def test_valid_payload(self):self.assertTrue(valid_result(payload(),2048))
    def test_wrong_budget(self):self.assertFalse(valid_result(payload(),4096))
    def test_missing_run(self):
        data=payload();data['runs'].pop();self.assertFalse(valid_result(data,2048))
    def test_missing_phase(self):
        data=payload();data['measurements'].pop();self.assertFalse(valid_result(data,2048))
    def test_limit_mismatch(self):
        data=payload();data['measurements'][0]['address_space_hard_bytes']=1;self.assertFalse(valid_result(data,2048))
    def test_rss_decreases(self):
        data=payload();data['measurements'][1]['process_lifetime_peak_rss_kib']=100;self.assertFalse(valid_result(data,2048))
    def test_sqlite_failure(self):
        data=payload();data['sqlite_checks_passed']=False;self.assertFalse(valid_result(data,2048))
    def test_panel_failure(self):
        data=payload();data['panel_read_errors']=1;self.assertFalse(valid_result(data,2048))
    def test_accounting_failure(self):
        data=payload();data['runs'][0]['accounting_valid']=False;self.assertFalse(valid_result(data,2048))
    def test_vm_mismatch_never_runs(self):
        with tempfile.TemporaryDirectory() as directory,patch('immune_local.low_memory.guest_memory',return_value=parse_meminfo(MEM)):
            def runner(*args,**kwargs):self.fail('No debe iniciar auxiliar.')
            report=evaluate(Path(directory),Path('fake.py'),4096,runner)
            self.assertEqual(report['status'],'vm_size_mismatch');self.assertEqual(report['profiles'],[])
    def test_nonzero_never_completed(self):
        def runner(argv,**kwargs):return 1,json.dumps(payload(kwargs['memory_mb']))
        with tempfile.TemporaryDirectory() as directory,patch('immune_local.low_memory.guest_memory',return_value=parse_meminfo(MEM)):
            report=evaluate(Path(directory),Path('fake.py'),runner=runner)
        self.assertEqual(report['status'],'incomplete')
    def test_invalid_output_never_completed(self):
        with tempfile.TemporaryDirectory() as directory,patch('immune_local.low_memory.guest_memory',return_value=parse_meminfo(MEM)):
            report=evaluate(Path(directory),Path('fake.py'),runner=lambda *a,**k:(0,'invalid'))
        self.assertEqual(report['status'],'incomplete')
    def test_requested_limits_and_no_full_claim(self):
        calls=[]
        def runner(argv,**kwargs):calls.append(kwargs);return 0,json.dumps(payload(kwargs['memory_mb']))
        with tempfile.TemporaryDirectory() as directory,patch('immune_local.low_memory.guest_memory',return_value=parse_meminfo(MEM)):
            report=evaluate(Path(directory),Path('fake.py'),runner=runner)
        self.assertEqual([c['memory_mb'] for c in calls],[2048,4096])
        self.assertEqual(report['status'],'process_profiles_completed')
        self.assertFalse(report['full_stack_validated']);self.assertFalse(report['slm_run'])
    def test_size_change_not_accepted(self):
        def runner(argv,**kwargs):return 0,json.dumps(payload(kwargs['memory_mb']))
        with tempfile.TemporaryDirectory() as directory,patch('immune_local.low_memory.guest_memory',side_effect=[parse_meminfo(MEM),{'MemTotal_mib':8192}]):
            report=evaluate(Path(directory),Path('fake.py'),2048,runner)
        self.assertEqual(report['status'],'incomplete')

if __name__=='__main__':unittest.main()
