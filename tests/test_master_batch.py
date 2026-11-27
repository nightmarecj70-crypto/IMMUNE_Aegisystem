"""Pruebas benignas del AST por ventanas y del trabajo en segundo plano."""
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from immune_local.batch_analysis import analyze_batch,operation_location
from immune_local.chunking import iter_chunks
from batch_immune import start_job,read_small,supervise

class BatchTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
    def file(self,name,text):
        p=self.root/name;p.write_text(text,encoding='utf-8');return p
    def run_batch(self,paths,**kwargs):
        output=io.StringIO();kwargs.setdefault('pause_seconds',0)
        summary=analyze_batch(paths,output,**kwargs)
        rows=[json.loads(x) for x in output.getvalue().splitlines()]
        return summary,rows
    def test_control_has_no_signal_but_not_safe(self):
        summary,rows=self.run_batch([self.file('control.py','def add(a,b):\n    return a+b\n')])
        self.assertEqual(summary['status'],'completed');self.assertEqual(summary['windows_with_signal'],0)
        self.assertIsNone(summary['safe']);self.assertFalse(summary['coverage_complete'])
    def test_eval_requests_review_without_execution(self):
        summary,rows=self.run_batch([self.file('sample.py','eval(user_input)\n')])
        self.assertEqual(summary['windows_with_signal'],1)
        self.assertEqual(rows[0]['operations'][0]['code'],'dynamic_execution_review')
        self.assertFalse(summary['samples_executed']);self.assertFalse(summary['slm_run'])
    def test_source_text_not_saved(self):
        _,rows=self.run_batch([self.file('private.py','secret_marker = 123\neval(user_input)\n')])
        text=json.dumps(rows)
        self.assertNotIn('secret_marker',text);self.assertNotIn('user_input',text)
        self.assertNotIn('expression',text)
    def test_multiple_files_sequential(self):
        summary,rows=self.run_batch([self.file('a.py','a=1\n'),self.file('b.py','eval(value)\n')])
        self.assertEqual([r['file_index'] for r in rows],[0,1])
        self.assertEqual(len(summary['files']),2)
    def test_empty_file_accounted(self):
        summary,rows=self.run_batch([self.file('empty.py','')])
        self.assertEqual(summary['chunks'],0);self.assertEqual(summary['files'][0]['status'],'completed')
    def test_parse_error_not_clean(self):
        summary,rows=self.run_batch([self.file('bad.py','def broken(\n')])
        self.assertEqual(summary['parse_error_windows'],1)
        self.assertIn('python_parse_error',rows[0]['limitations'])
    def test_split_context_is_explicit(self):
        summary,rows=self.run_batch([self.file('large.py','# comment\n'*100)],window_bytes=64,overlap_bytes=0)
        self.assertEqual(summary['partial_windows'],summary['chunks'])
        self.assertTrue(all('cross_chunk_context_not_resolved' in r['limitations'] for r in rows))
    def test_absolute_locations_with_unicode(self):
        text='name="é😀"; eval(value)\n';p=self.file('unicode.py',text)
        _,rows=self.run_batch([p]);op=rows[0]['operations'][0]
        self.assertEqual(text.encode()[op['start_byte']:op['end_byte']],b'eval(value)')
    def test_second_chunk_line_mapping(self):
        p=self.file('lines.py','# padding\n'*8+'eval(value)\n')
        _,rows=self.run_batch([p],window_bytes=64,overlap_bytes=0)
        operations=[op for r in rows for op in r['operations']]
        self.assertEqual(operations[0]['start_line'],9)
        self.assertEqual(p.read_bytes()[operations[0]['start_byte']:operations[0]['end_byte']],b'eval(value)')
    def test_missing_file_marks_incomplete_and_continues(self):
        summary,rows=self.run_batch([self.root/'missing',self.file('ok.py','a=1\n')])
        self.assertEqual(summary['status'],'completed_with_errors')
        self.assertEqual(summary['files'][0]['status'],'incomplete')
        self.assertEqual(summary['files'][1]['status'],'completed')
    def test_invalid_utf8_is_incomplete(self):
        p=self.root/'bad';p.write_bytes(b'\xff')
        summary,_=self.run_batch([p]);self.assertEqual(summary['files'][0]['status'],'incomplete')
    def test_global_chunk_budget(self):
        summary,_=self.run_batch([self.file('a.py','a=1\n'),self.file('b.py','b=1\n')],max_chunks=1)
        self.assertEqual(summary['status'],'completed_with_errors');self.assertEqual(summary['chunks'],1)
    def test_report_budget(self):
        summary,_=self.run_batch([self.file('many.py','eval(value)\n'*100)],max_output_bytes=1024)
        self.assertEqual(summary['status'],'completed_with_errors');self.assertLessEqual(summary['report_bytes'],1024)
    def test_cancel_before_analysis(self):
        with patch('immune_local.batch_analysis.analyze_structure') as analyzer:
            summary=analyze_batch([self.file('a.py','a=1\n')],io.StringIO(),cancel=lambda:True)
        self.assertEqual(summary['status'],'cancelled');analyzer.assert_not_called()
    def test_invalid_config(self):
        p=self.file('a.py','a=1\n')
        for options in ({'window_bytes':12001},{'overlap_bytes':-1},{'max_chunks':0},
                        {'pause_seconds':2},{'max_output_bytes':10}):
            with self.subTest(options=options),self.assertRaises(ValueError):self.run_batch([p],**options)
    def test_empty_or_excessive_file_list(self):
        for paths in ([],[self.root/'a']*33):
            with self.assertRaises(ValueError):self.run_batch(paths)
    def test_invalid_operation_location(self):
        p=self.file('a.py','a=1\n');chunk=next(iter_chunks(p))
        with self.assertRaises(ValueError):operation_location(chunk,{'code':'test','line':99,'col':0,'end_line':99,'end_col':0})
    def test_no_samples_executed_even_with_file_write_code(self):
        marker=self.root/'must_not_exist'
        text='open('+repr(str(marker))+', "w").write("no")\n'
        self.run_batch([self.file('never.py',text)]);self.assertFalse(marker.exists())
    def test_real_background_job(self):
        folder,process=start_job([self.file('a.py','eval(value)\n')],self.root/'reports')
        process.wait(timeout=10);result=read_small(folder/'result.json')
        self.assertEqual(result['status'],'completed');self.assertEqual(result['windows_with_signal'],1)
        self.assertTrue((folder/'report.html').is_file())
    def test_real_background_cancellation(self):
        p=self.file('long.py','# harmless\n'*20000)
        folder,process=start_job([p],self.root/'reports',window_bytes=64,overlap_bytes=0)
        (folder/'cancel').touch();process.wait(timeout=10)
        self.assertEqual(read_small(folder/'result.json')['status'],'cancelled')
    def test_real_timeout_then_new_job(self):
        p=self.file('long.py','# harmless\n'*20000)
        folder,process=start_job([p],self.root/'reports',window_bytes=64,overlap_bytes=0,timeout_seconds=1)
        process.wait(timeout=10)
        result=read_small(folder/'result.json')
        self.assertEqual(result['status'],'incomplete')
        self.assertEqual(result['reason'],'TimeoutError')
        self.assertFalse(result['partial_records_usable'])
        next_folder,next_process=start_job([self.file('next.py','a=1\n')],self.root/'reports')
        next_process.wait(timeout=10)
        self.assertEqual(read_small(next_folder/'result.json')['status'],'completed')
    def test_supervisor_timeout_marks_incomplete(self):
        folder=self.root/'job';folder.mkdir(mode=0o700)
        (folder/'config.json').write_text(json.dumps({'timeout_seconds':1}))
        with patch('batch_immune.bounded_run',side_effect=TimeoutError()):supervise(folder)
        result=read_small(folder/'result.json')
        self.assertEqual(result['status'],'incomplete');self.assertFalse(result['partial_records_usable'])
    def test_failed_auxiliary_not_completed(self):
        folder=self.root/'job';folder.mkdir(mode=0o700)
        (folder/'config.json').write_text(json.dumps({'timeout_seconds':1}))
        with patch('batch_immune.bounded_run',return_value=(9,'')):supervise(folder)
        self.assertEqual(read_small(folder/'result.json')['status'],'incomplete')
    def test_cli_missing_job_returns_error(self):
        script=Path(__file__).resolve().parents[1]/'batch_immune.py'
        run=subprocess.run([sys.executable,str(script),'status'],capture_output=True,text=True)
        self.assertEqual(run.returncode,1)
    def test_small_control_read_rejects_oversized_file(self):
        p=self.file('large.json',' '*131073)
        with self.assertRaises(ValueError):read_small(p)

if __name__=='__main__':unittest.main()
