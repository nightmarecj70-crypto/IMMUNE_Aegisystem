"""Retener evidencia sin convertir trazas incompletas en aprobaciones."""
import hashlib,json,os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from immune_local import sandbox_trace as monitor,authorized_sandbox as sandbox,integrated_lab

START='20 execve("/usr/bin/python3", ["python3", "-I", "-S", "/input/launcher.py", "/input/sample.py"], 0x0) = 0\n'
FILTER='20 seccomp(SECCOMP_SET_MODE_FILTER, 0, {len=10, filter=0x1}) = 0\n'
CONNECT='20 connect(3, {sa_family=AF_INET, sin_addr=inet_addr("192.0.2.1")}, 16) = -1 ENETUNREACH (Network unreachable)\n'
PENDING='10 exit_group(0 <unfinished ...>\n'
GOOD=(START+FILTER+CONNECT).encode()
BAD=GOOD+PENDING.encode()

class RetentionTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
  self.sample=self.root/'sample.py';self.sample.write_text('print("ficticio")\n');_,self.digest=sandbox.read_snapshot(self.sample)
  self.dest=self.root/'inconclusive.trace'
 def execute(self,raw,retain=True):
  def traced(argv,**kwargs):
   Path(argv[argv.index('-o')+1]).write_bytes(raw)
   return 0,'IMMUNE_POLICY:'+json.dumps(sandbox.POLICY)+'\n',''
  with patch.object(sandbox,'sandbox_probe',return_value={'available':True}),patch.object(monitor,'bounded_run',side_effect=traced):
   return monitor.execute_traced(self.sample,self.digest,True,retain_inconclusive_to=self.dest if retain else None)
 def test_incomplete_retained_stays_failed(self):
  result=self.execute(BAD)
  self.assertFalse(result['observation_completed']);self.assertFalse(monitor.fixture_event_check('network_denied',result))
  self.assertTrue(result['raw_trace_retained']);self.assertEqual(self.dest.read_bytes(),BAD)
  self.assertEqual(result['retained_trace_sha256'],hashlib.sha256(BAD).hexdigest())
  self.assertTrue(result['retained_trace_complete']);self.assertEqual(self.dest.stat().st_mode&0o777,0o600)
 def test_default_discards_raw(self):
  result=self.execute(BAD,False);self.assertFalse(result['raw_trace_retained']);self.assertFalse(self.dest.exists())
 def test_success_not_retained(self):
  result=self.execute(GOOD);self.assertTrue(result['observation_completed']);self.assertFalse(self.dest.exists());self.assertEqual(result['trace_retention_status'],'not_needed')
 def test_parser_error_retained(self):
  result=self.execute(b'\xff');self.assertFalse(result['observation_completed']);self.assertEqual(self.dest.read_bytes(),b'\xff')
 def test_orphan_resumption_retained(self):
  raw=GOOD+b'10 <... wait4 resumed>) = 1\n';result=self.execute(raw)
  self.assertFalse(result['observation_completed']);self.assertEqual(self.dest.read_bytes(),raw)
 def test_oversized_prefix_marked(self):
  result=self.execute(b'x'*(monitor.TRACE_LIMIT+1))
  self.assertFalse(result['observation_completed']);self.assertFalse(result['retained_trace_complete'])
  self.assertEqual(self.dest.stat().st_size,monitor.TRACE_LIMIT);self.assertEqual(result['trace_retention_status'],'retained_truncated_prefix')
 def test_no_trace_unavailable(self):
  with patch.object(monitor,'execute_authorized',return_value={'status':'unavailable'}):
   result=monitor.execute_traced('unused','unused',True,retain_inconclusive_to=self.dest)
  self.assertFalse(result['raw_trace_retained']);self.assertFalse(self.dest.exists());self.assertEqual(result['trace_retention_status'],'unavailable')
 def test_existing_destination_blocks_before_execution(self):
  self.dest.write_bytes(b'preserve')
  with patch.object(monitor,'execute_authorized') as run:
   with self.assertRaises(ValueError):monitor.execute_traced(self.sample,self.digest,True,retain_inconclusive_to=self.dest)
   run.assert_not_called()
  self.assertEqual(self.dest.read_bytes(),b'preserve')
 def test_destination_link_rejected(self):
  self.dest.symlink_to(self.sample)
  with self.assertRaises(ValueError):monitor.validate_retention_path(self.dest)
 def test_parent_link_rejected(self):
  alias=self.root/'alias';alias.symlink_to(self.root,target_is_directory=True)
  with self.assertRaises(ValueError):monitor.validate_retention_path(alias/'new.trace')
 def test_nonprivate_parent_rejected(self):
  child=self.root/'shared';child.mkdir(mode=0o755)
  with self.assertRaises(ValueError):monitor.validate_retention_path(child/'new.trace')
 def test_write_failure_visible(self):
  with patch.object(monitor,'retain_incomplete_trace',side_effect=OSError('disk failure')):result=self.execute(BAD)
  self.assertEqual(result['trace_retention_status'],'error');self.assertIn('disk failure',result['trace_retention_error']);self.assertFalse(result['observation_completed'])
 def test_pending_outside_interpreter(self):
  trace=monitor.parse_trace(BAD);row=trace['pending_details'][0]
  self.assertEqual(row,{'pid':10,'syscall':'exit_group','phase_at_start':'outside_authorized_interpreter','exit_marker_seen':False})
  self.assertEqual(trace['status'],'inconclusive')
 def test_exit_marker_never_clears_pending(self):
  trace=monitor.parse_trace(BAD+b'10 +++ exited with 0 +++\n')
  self.assertEqual(trace['pending_calls'],1);self.assertEqual(trace['status'],'inconclusive');self.assertTrue(trace['pending_details'][0]['exit_marker_seen'])
 def test_authorized_pending_phase(self):
  trace=monitor.parse_trace(GOOD+b'20 connect(3, SECRET_ARGUMENT <unfinished ...>\n')
  self.assertEqual(trace['pending_details'][0]['phase_at_start'],'authorized_interpreter_after_filter_load')
  self.assertNotIn('SECRET_ARGUMENT',json.dumps(trace['pending_details']))
 def test_prefilter_pending_phase(self):
  trace=monitor.parse_trace((START+'20 prctl(PR_SET_SECCOMP, <unfinished ...>\n').encode())
  self.assertEqual(trace['pending_details'][0]['phase_at_start'],'interpreter_before_filter_load')
 def test_details_budget_does_not_drop_pending_count(self):
  raw=GOOD+''.join(f'{pid} wait4(-1, <unfinished ...>\n' for pid in range(100,170)).encode()
  trace=monitor.parse_trace(raw);self.assertEqual(trace['pending_calls'],70);self.assertEqual(len(trace['pending_details']),64);self.assertTrue(trace['pending_details_truncated']);self.assertEqual(trace['status'],'inconclusive')
 def test_resumed_exit_stays_accepted(self):
  trace=monitor.parse_trace(BAD+b'10 <... exit_group resumed>) = ?\n')
  self.assertEqual(trace['status'],'observed');self.assertEqual(trace['pending_details'],[]);self.assertEqual(trace['pending_calls'],0)
 def test_integrated_fixed_cases_enable_capture(self):
  paths=[]
  def execute(path,digest,authorized,**kwargs):
   self.assertTrue(authorized);paths.append(kwargs['retain_inconclusive_to']);return {'status':'completed_unclassified'}
  with patch.object(monitor,'execute_traced',side_effect=execute),patch.object(monitor,'fixture_event_check',return_value=True):
   result=integrated_lab.component('sandbox',self.root,1)
  self.assertEqual(result['status'],'passed');self.assertEqual(len(paths),4);self.assertEqual(len(set(paths)),4)
  self.assertTrue(all(p.parent==self.root and p.suffix=='.trace' for p in paths))

if __name__=='__main__':unittest.main()
