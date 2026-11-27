"""Fragmentación con muestras benignas y lectura acotada."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from immune_local.chunking import iter_chunks


class ChunkingTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/'sample.txt'
    def write(self,data):self.path.write_bytes(data);return self.path
    def check_coverage(self,data,**options):
        self.write(data);chunks=list(iter_chunks(self.path,window_bytes=64,**options))
        covered=0
        for chunk in chunks:
            raw=chunk.text.encode('utf-8')
            self.assertEqual(data[chunk.start_byte:chunk.end_byte],raw)
            self.assertLessEqual(len(raw),64)
            self.assertLessEqual(chunk.start_byte,covered)
            self.assertGreater(chunk.end_byte,covered)
            prefix=data[:chunk.start_byte].decode('utf-8')
            self.assertEqual(chunk.start_line,1+prefix.count('\n'))
            self.assertEqual(chunk.start_column,len(prefix.rsplit('\n',1)[-1]))
            covered=chunk.end_byte
        self.assertEqual(covered,len(data))
        return chunks
    def test_empty_file(self):self.write(b'');self.assertEqual(list(iter_chunks(self.path)),[])
    def test_small_file(self):self.assertEqual(len(self.check_coverage(b'hello',overlap_bytes=0)),1)
    def test_exact_window(self):self.assertEqual(len(self.check_coverage(b'a'*64,overlap_bytes=0)),1)
    def test_overlap_coverage(self):self.check_coverage(b'abc\n'*200,overlap_bytes=16)
    def test_no_overlap_coverage(self):self.check_coverage(b'abc\n'*200,overlap_bytes=0)
    def test_multibyte_long_line(self):self.check_coverage(('日本語😀é'*100).encode(),overlap_bytes=15)
    def test_newline_preferred(self):
        chunks=self.check_coverage(b'a'*40+b'\n'+b'b'*100,overlap_bytes=8)
        self.assertEqual(chunks[0].boundary,'newline');self.assertEqual(chunks[0].end_byte,41)
    def test_crlf_preserved(self):self.check_coverage(b'hello\r\n'*100,overlap_bytes=8)
    def test_invalid_utf8_rejected(self):
        self.write(b'hello\xff')
        with self.assertRaises(UnicodeError):list(iter_chunks(self.path))
    def test_nul_rejected(self):
        self.write(b'hello\x00')
        with self.assertRaises(ValueError):list(iter_chunks(self.path))
    def test_invalid_limits(self):
        self.write(b'hello')
        for options in ({'window_bytes':63},{'window_bytes':65537},{'overlap_bytes':-1},
                        {'overlap_bytes':3000},{'max_chunks':0},{'max_file_bytes':-1},{'window_bytes':True}):
            with self.subTest(options=options),self.assertRaises(ValueError):list(iter_chunks(self.path,**options))
    def test_file_size_limit(self):
        self.write(b'a'*65)
        with self.assertRaises(ValueError):list(iter_chunks(self.path,max_file_bytes=64))
    def test_chunk_count_limit_is_incomplete(self):
        self.write(b'a'*200)
        with self.assertRaises(ValueError):list(iter_chunks(self.path,64,0,max_chunks=1))
    def test_symlink_refused(self):
        self.write(b'hello');link=self.path.with_name('link');link.symlink_to(self.path)
        with self.assertRaises(ValueError):list(iter_chunks(link))
    def test_directory_refused(self):
        with self.assertRaises((ValueError,OSError)):list(iter_chunks(self.path.parent))
    def test_file_mutation_refused_at_end(self):
        self.write(b'a'*200);iterator=iter_chunks(self.path,64,0);next(iterator)
        with self.path.open('ab') as target:target.write(b'changed')
        with self.assertRaises(ValueError):list(iterator)
    def test_replacement_refused_at_end(self):
        self.write(b'a'*200);iterator=iter_chunks(self.path,64,0);next(iterator)
        other=self.path.with_name('other');other.write_bytes(b'b'*200);other.replace(self.path)
        with self.assertRaises(ValueError):list(iterator)
    def test_metadata_excludes_text(self):
        self.write(b'private fictitious text');metadata=next(iter_chunks(self.path)).metadata()
        self.assertNotIn('text',metadata);self.assertEqual(len(metadata['sha256']),64)
    def test_buffer_reads_are_bounded(self):
        self.write(b'a'*200000)
        original=__import__('os').fdopen;reads=[]
        class Reader:
            def __init__(self,source):self.source=source
            def __enter__(self):return self
            def __exit__(self,*args):self.source.close()
            def fileno(self):return self.source.fileno()
            def read(self,size):reads.append(size);return self.source.read(size)
        with patch('immune_local.chunking.os.fdopen',side_effect=lambda fd,mode:Reader(original(fd,mode))):
            count=sum(1 for _ in iter_chunks(self.path,64,8))
        self.assertGreater(count,100);self.assertTrue(all(0<size<=65 for size in reads))
    def test_cli_report_and_failure_exit(self):
        self.write(b'hello')
        script=Path(__file__).resolve().parents[1]/'lab_chunking.py'
        for data,expected in ((b'hello',0),(b'\xff',1)):
            self.write(data)
            run=subprocess.run([sys.executable,str(script),'--file',str(self.path),
                                '--reports',str(self.path.parent/'reports')],capture_output=True,text=True)
            self.assertEqual(run.returncode,expected,run.stderr)
        reports=list((self.path.parent/'reports').glob('*/report.json'))
        states={json.loads(p.read_text())['status'] for p in reports}
        self.assertEqual(states,{'completed','incomplete'})

if __name__=='__main__':unittest.main()
