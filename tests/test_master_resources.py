"""Verificar unidades, datos ausentes, identidades y límites de la medición."""
import copy
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock,patch
from immune_local.resource_monitor import (parse_stat,parse_status,process_sample,temperature_sample,
    cpu_interval,distribution,summarize,render_report,write_report)
from immune_local.resource_lab import validate_parameters,fixed_dataset,run_lab,stop_worker,ROOT,process_sample as real_sample


def stat_line(comm='worker',user=150,kernel=50,start=77):
    fields=['S']+['0']*21
    fields[11]=str(user);fields[12]=str(kernel);fields[19]=str(start)
    return '123 ('+comm+') '+' '.join(fields)


def row(phase='load',elapsed=1,cpu=20):
    return {'phase':phase,'elapsed_seconds':elapsed,'interval_seconds':.5,
            'worker':{'rss_mib':12,'hwm_mib':14,'start_ticks':10,'cpu_seconds':1},
            'monitor':{'rss_mib':15,'hwm_mib':16,'start_ticks':20,'cpu_seconds':2},
            'worker_cpu_percent':cpu,'monitor_cpu_percent':2,
            'temperature':{'status':'unavailable','readings':[]}}

class MetricTests(unittest.TestCase):
    def test_stat_units(self):self.assertEqual(parse_stat(stat_line(),100),{'cpu_seconds':2,'start_ticks':77})
    def test_stat_spaces_and_parentheses(self):self.assertEqual(parse_stat(stat_line('name (with) spaces)'),100)['cpu_seconds'],2)
    def test_short_stat_rejected(self):
        with self.assertRaises(ValueError):parse_stat('1 (worker) S',100)
    def test_missing_stat_parentheses_rejected(self):
        with self.assertRaises(ValueError):parse_stat('bad stat',100)
    def test_bad_ticks_rejected(self):
        with self.assertRaises(ValueError):parse_stat(stat_line(),0)
    def test_negative_cpu_rejected(self):
        with self.assertRaises(ValueError):parse_stat(stat_line(user=-100,kernel=0),100)
    def test_status_kib_to_mib(self):
        self.assertEqual(parse_status('VmRSS: 10240 kB\nVmHWM: 12288 kB\n'),{'rss_mib':10,'hwm_mib':12})
    def test_missing_rss_not_zero(self):
        with self.assertRaises(ValueError):parse_status('Name: worker\n')
    def test_missing_peak_is_null(self):self.assertIsNone(parse_status('VmRSS: 1024 kB')['hwm_mib'])
    def test_status_wrong_unit_rejected(self):
        with self.assertRaises(ValueError):parse_status('VmRSS: 10 MB')
    def test_negative_rss_rejected(self):
        with self.assertRaises(ValueError):parse_status('VmRSS: -10 kB')
    def test_process_reads_only_given_pid(self):
        with tempfile.TemporaryDirectory() as temp:
            base=Path(temp)/'123';base.mkdir();(base/'stat').write_text(stat_line());(base/'status').write_text('VmRSS: 2048 kB')
            self.assertEqual(process_sample(123,Path(temp),100)['rss_mib'],2)
    def test_cpu_percent_one_core(self):
        self.assertEqual(cpu_interval({'start_ticks':1,'cpu_seconds':2},{'start_ticks':1,'cpu_seconds':2.5},.5),100)
    def test_cpu_not_divided_by_machine_cores(self):
        with patch('os.cpu_count',return_value=8):
            self.assertEqual(cpu_interval({'start_ticks':1,'cpu_seconds':0},{'start_ticks':1,'cpu_seconds':1},1),100)
    def test_pid_reuse_rejected(self):
        with self.assertRaises(ValueError):cpu_interval({'start_ticks':1},{'start_ticks':2},1)
    def test_cpu_counter_decrease_rejected(self):
        with self.assertRaises(ValueError):cpu_interval({'start_ticks':1,'cpu_seconds':2},{'start_ticks':1,'cpu_seconds':1},1)
    def test_nonpositive_interval_rejected(self):
        with self.assertRaises(ValueError):cpu_interval({}, {},0)
    def test_empty_distribution_null(self):self.assertIsNone(distribution([])['max'])
    def test_percentile_nearest_rank(self):self.assertEqual(distribution(list(range(1,101)))['p95'],95)
    def test_nonfinite_metric_rejected(self):
        with self.assertRaises(ValueError):distribution([math.nan])
    def test_no_temperature_is_unavailable(self):
        with tempfile.TemporaryDirectory() as temp:
            result=temperature_sample(Path(temp));self.assertEqual(result['status'],'unavailable');self.assertEqual(result['readings'],[])
    def test_hwmon_millidegrees(self):
        with tempfile.TemporaryDirectory() as temp:
            base=Path(temp)/'class/hwmon/hwmon0';base.mkdir(parents=True)
            (base/'temp1_input').write_text('42500');(base/'name').write_text('chip');(base/'temp1_label').write_text('sensor')
            result=temperature_sample(Path(temp));self.assertEqual(result['readings'][0]['celsius'],42.5)
    def test_thermal_zone(self):
        with tempfile.TemporaryDirectory() as temp:
            base=Path(temp)/'class/thermal/thermal_zone0';base.mkdir(parents=True)
            (base/'temp').write_text('37000');(base/'type').write_text('virtual')
            self.assertEqual(temperature_sample(Path(temp))['readings'][0]['label'],'virtual')
    def test_bad_temperature_not_zero(self):
        with tempfile.TemporaryDirectory() as temp:
            base=Path(temp)/'class/hwmon/hwmon0';base.mkdir(parents=True);(base/'temp1_input').write_text('garbage')
            result=temperature_sample(Path(temp));self.assertEqual(result['status'],'unavailable');self.assertEqual(result['failed_reads'],1)
    def test_out_of_range_temperature_excluded(self):
        with tempfile.TemporaryDirectory() as temp:
            base=Path(temp)/'class/hwmon/hwmon0';base.mkdir(parents=True);(base/'temp1_input').write_text('999000')
            self.assertFalse(temperature_sample(Path(temp))['readings'])
    def test_phases_separated(self):
        result=summarize([row('idle',cpu=0),row('load',cpu=20)])
        self.assertEqual(result['idle']['worker_cpu_mean_percent_one_core'],0)
        self.assertEqual(result['load']['worker_cpu_mean_percent_one_core'],20)
    def test_cpu_mean_weighted_by_time(self):
        a=row(cpu=0);b=row(cpu=100);b['interval_seconds']=1.5
        self.assertEqual(summarize([a,b])['load']['worker_cpu_mean_percent_one_core'],75)
    def test_first_sample_has_no_cpu_interval(self):
        a=row();a['worker_cpu_percent']=None;a['monitor_cpu_percent']=None;a['interval_seconds']=None
        self.assertIsNone(summarize([a])['load']['worker_cpu_mean_percent_one_core'])
    def test_sensor_absent_not_zero_in_summary(self):self.assertIsNone(summarize([row()])['load']['sensor_max_celsius'])
    def test_rss_sum_is_explicit_not_unique(self):self.assertEqual(summarize([row()])['load']['sum_rss_mib_not_unique']['max'],27)
    def test_summary_does_not_modify_samples(self):
        rows=[row()];before=copy.deepcopy(rows);summarize(rows);self.assertEqual(rows,before)
    def test_valid_bounded_parameters(self):validate_parameters(30,3,.5,25)
    def test_invalid_parameters(self):
        for args in ((0,3,.5,25),(301,3,.5,25),(30,0,.5,25),(30,3,0,25),(30,3,.5,101),(math.inf,3,.5,25),(math.nan,3,.5,25),(True,3,.5,25)):
            with self.subTest(args=args),self.assertRaises(ValueError):validate_parameters(*args)
    def test_fixed_dataset_identity(self):self.assertEqual(len(fixed_dataset()['cases']),24)
    def test_modified_dataset_refused(self):
        with patch('pathlib.Path.read_bytes',return_value=b'{}'):
            with self.assertRaises(ValueError):fixed_dataset()
    def test_stop_targets_owned_group(self):
        process=Mock(pid=789);process.poll.return_value=None
        with patch('os.killpg') as kill:
            stop_worker(process);kill.assert_called_once_with(789,signal.SIGKILL);process.wait.assert_called_once()
    def test_exited_worker_not_signalled(self):
        process=Mock(pid=789);process.poll.return_value=0
        with patch('os.killpg') as kill:stop_worker(process);kill.assert_not_called()
    def test_already_exited_group_cleanup(self):
        process=Mock(pid=789);process.poll.return_value=None
        with patch('os.killpg',side_effect=ProcessLookupError):stop_worker(process)
        process.wait.assert_called_once()

class IntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch('immune_local.resource_lab.process_sample',wraps=real_sample) as sample:
            cls.report=run_lab(duration=1,idle=.3,interval=.1,rate=10,
                               temperature_reader=lambda:{'status':'unavailable','readings':[]})
            cls.sample_pids=[call.args[0] for call in sample.call_args_list]
    def test_monitor_reads_self_alias(self):
        self.assertIn('self',self.sample_pids)
    def test_only_worker_and_monitor_sampled(self):
        self.assertEqual(len(set(self.sample_pids)),2)
    def test_live_fixed_workload_completed(self):
        self.assertEqual(self.report['status'],'completed',self.report['errors'])
        self.assertGreater(self.report['worker_result']['cases_analyzed'],0)
    def test_live_no_sample_execution_or_slm(self):
        self.assertFalse(self.report['samples_executed']);self.assertFalse(self.report['slm_run'])
    def test_live_temperature_truthful(self):
        self.assertEqual(self.report['temperature']['status'],'unavailable')
        self.assertFalse(self.report['thermal_safety_certified'])
    def test_live_load_intervals_recorded(self):
        self.assertGreater(self.report['summary']['load']['worker_cpu_percent_one_core']['samples'],0)
    def test_report_saved_and_html_safe(self):
        r=copy.deepcopy(self.report);r['status']='<script>alert(1)</script>'
        rendered=render_report(r);self.assertNotIn('<script>',rendered);self.assertIn('&lt;script&gt;',rendered)
        with tempfile.TemporaryDirectory() as temp:
            folder=write_report(self.report,temp)
            self.assertEqual(json.loads((folder/'report.json').read_text()),self.report)
            self.assertIn('No disponible',(folder/'report.html').read_text())
    def test_partial_report_on_cancellation(self):
        with patch('immune_local.resource_lab.process_sample',side_effect=KeyboardInterrupt):
            r=run_lab(1,.3,.1,10)
        self.assertEqual(r['status'],'cancelled');self.assertFalse(r['measurement_completed'])
    def test_supervisor_deadline_stops_worker(self):
        with patch('immune_local.resource_lab.time.monotonic',return_value=1e20):
            r=run_lab(1,.3,.1,10)
        self.assertEqual(r['status'],'incomplete')
        self.assertTrue(any('Tiempo máximo' in error for error in r['errors']))
    def test_invalid_cli_returns_error(self):
        result=subprocess.run([sys.executable,str(ROOT/'lab_resource_usage.py'),'--duration','999'],capture_output=True,text=True)
        self.assertEqual(result.returncode,2)

if __name__=='__main__':unittest.main()
