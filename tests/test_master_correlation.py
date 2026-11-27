"""Relaciones de laboratorio: ubicaciones comprobables, sin ejecutar las muestras."""
import copy
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from immune_local.batch_analysis import analyze_batch
from immune_local.event_correlation import correlate_job

SAMPLE='eval(user_input)\n'+'# padding\n'*12+'import subprocess\nsubprocess.run(command, shell=True)\n'

class CorrelationTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.job=Path(self.temp.name)
    def build(self,texts=None,window=128,overlap=16):
        paths=[]
        for index,text in enumerate(texts or [SAMPLE]):
            p=self.job/f'file{index}.py';p.write_text(text,encoding='utf-8');paths.append(p)
        output=io.StringIO();summary=analyze_batch(paths,output,window_bytes=window,overlap_bytes=overlap,pause_seconds=0)
        (self.job/'windows.jsonl').write_text(output.getvalue(),encoding='utf-8')
        (self.job/'result.json').write_text(json.dumps(summary),encoding='utf-8')
        return summary,[json.loads(row) for row in output.getvalue().splitlines()]
    def save(self,summary,rows):
        (self.job/'result.json').write_text(json.dumps(summary),encoding='utf-8')
        (self.job/'windows.jsonl').write_text(''.join(json.dumps(row)+'\n' for row in rows),encoding='utf-8')
    def test_cross_chunk_hypothesis_with_locations(self):
        self.build();report=correlate_job(self.job)
        self.assertEqual(report['hypotheses_count'],1)
        pair=report['hypotheses'][0]
        self.assertFalse(pair['data_flow_validated']);self.assertTrue(pair['partial_context'])
        raw=SAMPLE.encode()
        for op in pair['evidence']:
            self.assertIn(raw[op['start_byte']:op['end_byte']],(b'eval(user_input)',b'subprocess.run(command, shell=True)'))
    def test_control_no_hypothesis_not_safe(self):
        self.build(['a=1\nb=2\n']);report=correlate_job(self.job)
        self.assertEqual(report['hypotheses_count'],0);self.assertIsNone(report['safe'])
    def test_same_window_not_cross_chunk(self):
        self.build([SAMPLE],window=8192,overlap=512)
        self.assertEqual(correlate_job(self.job)['hypotheses_count'],0)
    def test_different_files_not_joined(self):
        self.build(['eval(user_input)\n','import subprocess\nsubprocess.run(command,shell=True)\n'])
        self.assertEqual(correlate_job(self.job)['hypotheses_count'],0)
    def test_same_operation_code_not_pattern(self):
        self.build(['eval(a)\n'+'# padding\n'*12+'eval(b)\n'])
        self.assertEqual(correlate_job(self.job)['hypotheses_count'],0)
    def test_distance_threshold(self):
        self.build();self.assertEqual(correlate_job(self.job,max_distance_bytes=10)['hypotheses_count'],0)
    def test_overlap_deduplicated(self):
        self.build(['# padding\n'*10+'eval(user_input)\n'+'# tail\n'*40],overlap=32)
        report=correlate_job(self.job)
        self.assertEqual(report['unique_operations'],1)
        self.assertGreaterEqual(report['duplicate_operations_removed'],1)
    def test_incomplete_file_excluded(self):
        summary,rows=self.build();summary['status']='completed_with_errors';summary['files'][0]['status']='incomplete'
        self.save(summary,rows);report=correlate_job(self.job)
        self.assertEqual(report['unique_operations'],0)
        self.assertEqual(report['excluded_operations_from_incomplete_files'],2)
    def test_cancelled_or_running_job_rejected(self):
        summary,rows=self.build()
        for status in ('cancelled','running','queued','incomplete'):
            summary['status']=status;self.save(summary,rows)
            with self.subTest(status=status),self.assertRaises(ValueError):correlate_job(self.job)
    def test_incorrect_count_rejected(self):
        summary,rows=self.build();summary['chunks']+=1;self.save(summary,rows)
        with self.assertRaises(ValueError):correlate_job(self.job)
    def test_operation_outside_chunk_rejected(self):
        summary,rows=self.build();rows[0]['operations'][0]['end_byte']=999999;self.save(summary,rows)
        with self.assertRaises(ValueError):correlate_job(self.job)
    def test_unknown_operation_rejected(self):
        summary,rows=self.build();rows[0]['operations'][0]['code']='made_up';self.save(summary,rows)
        with self.assertRaises(ValueError):correlate_job(self.job)
    def test_bad_digest_rejected(self):
        summary,rows=self.build();rows[0]['chunk']['sha256']='bad';self.save(summary,rows)
        with self.assertRaises(ValueError):correlate_job(self.job)
    def test_record_sequence_rejected(self):
        summary,rows=self.build();rows[1]['chunk']['index']=7;self.save(summary,rows)
        with self.assertRaises(ValueError):correlate_job(self.job)
    def test_symlink_input_rejected(self):
        self.build();original=self.job/'windows.jsonl';copy_path=self.job/'copy';original.rename(copy_path);original.symlink_to(copy_path)
        with self.assertRaises(ValueError):correlate_job(self.job)
    def test_duplicate_json_keys_rejected(self):
        self.build();(self.job/'result.json').write_text('{"status":"completed","status":"running"}')
        with self.assertRaises(ValueError):correlate_job(self.job)
    def test_oversized_line_rejected(self):
        self.build();(self.job/'windows.jsonl').write_text(' '*65537)
        with self.assertRaises(ValueError):correlate_job(self.job)
    def test_metadata_budget_refuses_partial_result(self):
        self.build()
        with self.assertRaises(ValueError):correlate_job(self.job,max_operations=1)
    def test_hypothesis_budget_refuses_partial_result(self):
        summary,rows=self.build()
        extra=copy.deepcopy(rows[1]['operations'][0])
        extra['code']='pickle_deserialization_review'
        rows[1]['operations'].append(extra);self.save(summary,rows)
        with self.assertRaises(ValueError):correlate_job(self.job,max_hypotheses=1)
    def test_bad_parameters(self):
        self.build()
        for options in ({'max_distance_bytes':-1},{'max_operations':True},{'max_hypotheses':0}):
            with self.subTest(options=options),self.assertRaises(ValueError):correlate_job(self.job,**options)
    def test_no_source_text_or_activation_in_report(self):
        self.build();report=correlate_job(self.job);text=json.dumps(report)
        self.assertNotIn('user_input',text);self.assertNotIn('subprocess.run',text)
        self.assertFalse(report['samples_executed']);self.assertFalse(report['slm_run'])
        self.assertFalse(report['active_rules_changed']);self.assertFalse(report['zero_day_confirmed'])
    def test_provenance_hash_changes_with_valid_metadata_change(self):
        summary,rows=self.build();before=correlate_job(self.job)['provenance']['summary_sha256']
        summary['elapsed_seconds']=123;self.save(summary,rows)
        self.assertNotEqual(before,correlate_job(self.job)['provenance']['summary_sha256'])
    def test_cli_blocked_has_no_hypotheses(self):
        summary,rows=self.build();summary['status']='cancelled';self.save(summary,rows)
        script=Path(__file__).resolve().parents[1]/'lab_event_correlation.py'
        run=subprocess.run([sys.executable,str(script),'--job',str(self.job),'--reports',str(self.job/'reports')],capture_output=True,text=True)
        self.assertEqual(run.returncode,1)
        report=json.loads(next((self.job/'reports').glob('*/report.json')).read_text())
        self.assertEqual(report['status'],'blocked');self.assertEqual(report['hypotheses'],[])

if __name__=='__main__':unittest.main()
