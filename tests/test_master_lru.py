"""LRU diferida, caducidad y persistencia: solo bases temporales ficticias."""
import json
from pathlib import Path
import tempfile
import unittest
from immune_local.storage import Store,digest
from immune_local.result_cache import ResultCache,metadata
from immune_local.code_structure_current import analyze_structure

class LRUTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.store=Store(Path(self.temp.name)/'state')
        self.now=100.;self.cache=ResultCache(self.store,max_rows=2,clock=lambda:self.now)
        self.policy='a'*64;self.meta=metadata(analyze_structure('x=1'))
    def tearDown(self):self.cache.close();self.store.close();self.temp.cleanup()
    def put(self,name,ttl=3600):return self.cache.put(digest(name.encode()),self.policy,self.meta,ttl)
    def get(self,name):return self.cache.get(digest(name.encode()),self.policy)
    def test_recent_access_retained(self):
        self.put('A');self.now+=1;self.put('B');self.get('A');self.put('C')
        self.assertIsNotNone(self.get('A'));self.assertIsNone(self.get('B'));self.assertIsNotNone(self.get('C'))
    def test_expired_before_recent(self):
        self.put('A',ttl=1);self.put('B');self.get('A');self.now+=2;self.put('C')
        self.assertIsNone(self.get('A'));self.assertIsNotNone(self.get('B'))
    def test_reads_no_db_writes(self):
        self.put('A');before=self.cache.db.total_changes
        for _ in range(50):self.get('A')
        self.assertEqual(before,self.cache.db.total_changes)
        self.assertEqual(self.cache.stats()['pending_access_rows'],1)
    def test_close_persists_recency(self):
        self.put('A');self.put('B');self.get('A');self.assertTrue(self.cache.close())
        self.cache=ResultCache(self.store,max_rows=2,clock=lambda:self.now);self.put('C')
        self.assertIsNotNone(self.get('A'));self.assertIsNone(self.get('B'))
    def test_failed_write_keeps_pending(self):
        self.put('A');self.get('A');self.store.db.execute('BEGIN IMMEDIATE')
        try:self.assertFalse(self.put('B'));self.assertEqual(len(self.cache.pending_access),1)
        finally:self.store.db.rollback()
        self.assertTrue(self.put('B'));self.assertEqual(len(self.cache.pending_access),0)
    def test_close_busy_reported(self):
        self.put('A');self.get('A');self.store.db.execute('BEGIN IMMEDIATE')
        try:self.assertFalse(self.cache.close());self.assertTrue(self.cache.recency_flush_failed)
        finally:self.store.db.rollback()
    def test_close_idempotent(self):self.assertTrue(self.cache.close());self.assertTrue(self.cache.close())
    def test_unreadable_not_touched(self):
        self.put('A')
        with self.cache.db:self.cache.db.execute("UPDATE analysis_cache_v1 SET payload='broken'")
        self.assertIsNone(self.get('A'));self.assertEqual(len(self.cache.pending_access),0)
    def test_clock_rollback_misses(self):
        self.put('A');self.now=99;self.assertIsNone(self.get('A'));self.assertEqual(len(self.cache.pending_access),0)
    def test_many_reads_single_pending(self):
        self.put('A')
        for _ in range(1000):self.get('A')
        self.assertEqual(len(self.cache.pending_access),1)
    def test_capacity_maintained(self):
        for i in range(20):self.put(str(i));self.get(str(i))
        self.assertEqual(self.cache.stats()['rows'],2)
    def test_trust_untouched(self):
        self.store.trust('https://example.invalid');self.put('A');self.put('B');self.put('C')
        self.assertIsNotNone(self.store.trusted('https://example.invalid'))
    def test_hypotheses_untouched(self):
        with self.store.db:self.store.db.execute("INSERT INTO hypotheses(job_id,status,content) VALUES(1,'pending_review','{}')")
        self.put('A');self.put('B');self.put('C')
        self.assertEqual(self.store.db.execute('SELECT count(*) FROM hypotheses').fetchone()[0],1)
    def test_policy_scoped(self):
        self.put('A');self.assertIsNone(self.cache.get(digest(b'A'),'b'*64))
    def test_legacy_schema_migrates(self):
        self.cache.close()
        with self.store.db:
            self.store.db.execute('DROP TABLE analysis_cache_v1')
            self.store.db.execute('CREATE TABLE analysis_cache_v1(sha256 TEXT,policy TEXT,created REAL,expires REAL,payload TEXT,PRIMARY KEY(sha256,policy)) WITHOUT ROWID')
            self.store.db.execute('INSERT INTO analysis_cache_v1 VALUES(?,?,?,?,?)',(digest(b'A'),self.policy,100,200,json.dumps(self.meta)))
        self.cache=ResultCache(self.store,max_rows=2,clock=lambda:self.now)
        self.assertIsNotNone(self.get('A'));self.assertTrue(self.put('B'))
        self.assertIn('access_seq',[r[1] for r in self.cache.db.execute('PRAGMA table_info(analysis_cache_v1)')])
    def test_update_same_key(self):
        self.put('A');self.get('A');self.put('A');self.assertEqual(self.cache.stats()['rows'],1)
    def test_stats_honest(self):
        data=self.cache.stats();self.assertEqual(data['eviction'],'expired_then_buffered_lru')
        self.assertFalse(data['cross_process_order_exact']);self.assertFalse(data['hits_write_to_db'])

if __name__=='__main__':unittest.main()
