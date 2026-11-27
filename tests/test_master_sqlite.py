"""Regresión de almacenamiento y lotes atómicos, solo bases temporales."""
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from immune_local.storage import Store
from immune_local.sqlite_lab import measure

class SQLiteTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);self.store=Store(self.root/'state')
    def tearDown(self):self.store.close();self.temp.cleanup()
    def count(self):return self.store.db.execute('SELECT count(*) FROM events').fetchone()[0]
    def test_full_durability(self):self.assertEqual(self.store.db.execute('PRAGMA synchronous').fetchone()[0],2)
    def test_wal(self):self.assertEqual(self.store.db.execute('PRAGMA journal_mode').fetchone()[0],'wal')
    def test_cache_hint(self):self.assertEqual(self.store.db.execute('PRAGMA cache_size').fetchone()[0],-2048)
    def test_timeout_preserved(self):self.assertEqual(self.store.db.execute('PRAGMA busy_timeout').fetchone()[0],5000)
    def test_single_event(self):self.store.event('test',{'value':1});self.assertEqual(self.count(),1)
    def test_batch_exact_order(self):
        self.store.event_many([('test',{'i':i}) for i in range(32)])
        rows=self.store.db.execute('SELECT data FROM events ORDER BY id').fetchall()
        self.assertEqual([json.loads(r[0])['i'] for r in rows],list(range(32)))
    def test_empty_rejected(self):
        with self.assertRaises(ValueError):self.store.event_many([])
    def test_large_batch_rejected(self):
        with self.assertRaises(ValueError):self.store.event_many([('test',{})]*33)
        self.assertEqual(self.count(),0)
    def test_serialization_failure_atomic(self):
        with self.assertRaises(TypeError):self.store.event_many([('test',{}),('test',object())])
        self.assertEqual(self.count(),0)
    def test_sql_failure_rollback(self):
        self.store.db.execute("CREATE TRIGGER reject_event BEFORE INSERT ON events WHEN NEW.kind='reject' BEGIN SELECT RAISE(ABORT,'test'); END")
        with self.assertRaises(sqlite3.IntegrityError):self.store.event_many([('test',{}),('reject',{})])
        self.assertEqual(self.count(),0)
    def test_retention_exact(self):
        for start in range(0,2048,32):self.store.event_many([('test',{'i':i}) for i in range(start,start+32)])
        self.assertEqual(self.count(),2000)
        row=self.store.db.execute('SELECT data FROM events ORDER BY id LIMIT 1').fetchone()
        self.assertEqual(json.loads(row[0])['i'],48)
    def test_index_queue(self):
        plan=self.store.db.execute("EXPLAIN QUERY PLAN SELECT id FROM jobs WHERE sha256=? AND status='queued'",('a'*64,)).fetchall()
        self.assertTrue(any('jobs_sha_status' in row[3] for row in plan))
    def test_reopen_preserves(self):
        self.store.event('test',{'i':1});self.store.close();self.store=Store(self.root/'state')
        self.assertEqual(self.count(),1)
    def test_trust_preserved(self):
        self.store.trust('https://example.invalid');self.assertIsNotNone(self.store.trusted('https://example.invalid'))
        self.assertIsNone(self.store.trusted('https://sub.example.invalid'))
    def test_signature_preserved(self):
        self.store.signature('a'*64,'synthetic');self.assertEqual(self.store.db.execute('SELECT count(*) FROM signatures').fetchone()[0],1)
    def test_queue_dedup(self):
        first=self.store.enqueue(b'sample');self.assertEqual(first,self.store.enqueue(b'sample'))
        self.assertEqual(self.store.claim()['id'],first)
    def test_reads_no_writes(self):
        changes=self.store.db.total_changes
        for _ in range(10):self.store.trusted('https://example.invalid')
        self.assertEqual(self.store.db.total_changes,changes)
    def test_measure_real_local(self):
        report=measure(self.root/'bench')
        self.assertTrue(report['checks_passed']);self.assertFalse(report['slow_disk_tested'])
        self.assertEqual(report['current_batched']['commits_observed'],3)

if __name__=='__main__':unittest.main()
