"""Reloj doble: ninguna simulación acredita 48 horas reales."""
import json
from pathlib import Path
import tempfile
import unittest
from immune_local.soak_lab import validate_config,growth_assessment,run_job

class Clock:
    def __init__(self):self.now=0.;self.offset=0.
    def monotonic(self):return self.now
    def wall(self):return 1000+self.now+self.offset
    def sleep(self,value):self.now+=value
class Work:
    def __init__(self,folder):self.count=0
    def cycle(self):self.count+=1
    def stats(self):return {'cycles':self.count}
    def close(self):return True
class SoakTests(unittest.TestCase):
    def config(self,duration=3):return {'duration_seconds':duration,'interval_seconds':.2,'sample_seconds':1}
    def evaluate(self,work=Work,clock=None,setup=None):
        clock=clock or Clock()
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory)
            if setup:setup(folder)
            result=run_job(folder,self.config(),workload_factory=work,monotonic=clock.monotonic,
                wall=clock.wall,sleep=clock.sleep,sampler=lambda:{'rss_mib':20.,'cpu_seconds':0.1},apply_limits=False)
            self.assertEqual(json.loads((folder/'report.json').read_text())['status'],result['status']);return result
    def test_short_not_48h(self):
        r=self.evaluate();self.assertEqual(r['status'],'short_run_completed');self.assertFalse(r['forty_eight_hours_completed'])
    def test_cancel_marker(self):self.assertEqual(self.evaluate(setup=lambda p:(p/'stop.request').touch())['status'],'cancelled')
    def test_cycle_failure(self):
        class Broken(Work):
            def cycle(self):raise ValueError('synthetic failure')
        r=self.evaluate(Broken);self.assertEqual(r['status'],'failed');self.assertTrue(r['errors'])
    def test_close_failure(self):
        class Broken(Work):
            def close(self):return False
        self.assertEqual(self.evaluate(Broken)['status'],'failed')
    def test_wall_gap(self):
        clock=Clock()
        class Gap(Work):
            def cycle(self):super().cycle();clock.offset+=40
        self.assertEqual(self.evaluate(Gap,clock)['status'],'completed_with_observation_gaps')
    def test_bad_duration(self):
        for value in (0,172801,True,float('nan')):
            c=self.config();c['duration_seconds']=value
            with self.assertRaises(ValueError):validate_config(c)
    def test_missing_config(self):
        with self.assertRaises(ValueError):validate_config({})
    def test_bad_interval(self):
        c=self.config();c['interval_seconds']=0
        with self.assertRaises(ValueError):validate_config(c)
    def test_sample_budget(self):
        with self.assertRaises(ValueError):validate_config(self.config(172800))
    def test_48h_config(self):self.assertTrue(validate_config({'duration_seconds':172800,'interval_seconds':5,'sample_seconds':60}))
    def test_growth_windows(self):self.assertEqual(growth_assessment([20]*60,[40]*60,60)['status'],'insufficient_samples')
    def test_growth_not_leak_proof(self):
        r=growth_assessment([20]*60,[40]*60,120);self.assertEqual(r['status'],'review_growth');self.assertFalse(r['leak_confirmed'])
    def test_no_growth_not_exclusion(self):
        r=self.evaluate();self.assertFalse(r['memory_leak_excluded']);self.assertFalse(r['full_stack_validated'])
    def test_no_sample_execution(self):self.assertFalse(self.evaluate()['samples_executed'])
    def test_readings_recorded(self):self.assertGreaterEqual(self.evaluate()['samples'],2)

class RealCLITests(unittest.TestCase):
    # Arranques breves reales. Mantener vivo este proceso mientras termina el auxiliar propio.
    def start(self,seconds):
        import subprocess,sys
        self.root=Path(__file__).resolve().parents[1]
        command=subprocess.run([sys.executable,str(self.root/'lab_soak.py'),'start','--smoke-seconds',str(seconds)],
            capture_output=True,text=True,timeout=10)
        self.assertEqual(command.returncode,0,command.stdout+command.stderr)
        return Path(command.stdout.split('Trabajo: ')[1].splitlines()[0])
    def await_state(self,folder,terminal=True):
        import time
        deadline=time.monotonic()+12
        while time.monotonic()<deadline:
            data=json.loads((folder/'report.json').read_text())
            if (terminal and data['status'] not in ('starting','running')) or (not terminal and data['status']=='running'):return data
            time.sleep(.1)
        self.fail('Auxiliar sin evidencia esperada: '+str(data))
    def test_real_short_worker(self):
        folder=self.start(2);result=self.await_state(folder)
        self.assertEqual(result['status'],'short_run_completed');self.assertFalse(result['forty_eight_hours_completed'])
        self.assertEqual(result['errors'],[]);self.assertTrue(result['recency_saved_at_close'])
    def test_real_controlled_stop(self):
        import subprocess,sys
        folder=self.start(30);self.await_state(folder,False)
        command=subprocess.run([sys.executable,str(self.root/'lab_soak.py'),'stop','--job',str(folder)],capture_output=True,timeout=10)
        self.assertEqual(command.returncode,0)
        self.assertEqual(self.await_state(folder)['status'],'cancelled')

if __name__=='__main__':unittest.main()
