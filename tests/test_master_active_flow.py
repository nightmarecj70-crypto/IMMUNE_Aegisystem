"""Solo datos benignos, ejecutores dobles y estados temporales propios."""
import tempfile,unittest
from pathlib import Path
from immune_local.active_flow import ActiveFlow,digest

class FlowTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)/'state';self.flow=ActiveFlow(self.root);self.calls=[]
    def tearDown(self):self.flow.close();self.temp.cleanup()
    def submit(self,assessment='no_match'):return self.flow.submit(b'benign',lambda data:assessment)
    def approve(self,item):self.flow.approve(item,digest(b'benign'),True)
    def test_unreviewed_blocked(self):
        item=self.submit();self.assertFalse(self.flow.dispatch(item,self.calls.append)['runner_called']);self.assertEqual(self.calls,[])
    def test_approved_exact_bytes(self):
        item=self.submit();self.approve(item);self.flow.dispatch(item,self.calls.append);self.assertEqual(self.calls,[b'benign'])
    def test_no_match_not_auto_approved(self):self.assertEqual(self.flow.status(self.submit())['state'],'held')
    def test_review_explicit(self):item=self.submit('review');self.approve(item);self.assertEqual(self.flow.status(item)['state'],'approved')
    def test_matched_refused(self):
        item=self.submit('matched')
        with self.assertRaises(ValueError):self.approve(item)
    def test_unavailable_refused(self):
        item=self.submit('unavailable')
        with self.assertRaises(ValueError):self.approve(item)
    def test_scanner_failure_held(self):
        def broken(data):raise RuntimeError('double')
        item=self.flow.submit(b'benign',broken);self.assertEqual(self.flow.status(item)['assessment'],'unavailable')
    def test_bad_scanner_result(self):self.assertEqual(self.flow.status(self.submit('safe'))['assessment'],'unavailable')
    def test_hash_mismatch(self):
        item=self.submit()
        with self.assertRaises(ValueError):self.flow.approve(item,'wrong',True)
    def test_consent_required(self):
        item=self.submit()
        with self.assertRaises(ValueError):self.flow.approve(item,digest(b'benign'))
    def test_revoke(self):
        item=self.submit();self.approve(item);self.flow.revoke(item);self.assertFalse(self.flow.dispatch(item,self.calls.append)['runner_called'])
    def test_restoration_not_release(self):
        item=self.submit();self.assertEqual(self.flow.restore_bytes(item),b'benign');self.assertEqual(self.flow.status(item)['state'],'held')
    def test_duplicate_not_executed(self):
        item=self.submit();self.approve(item);self.flow.dispatch(item,self.calls.append);self.flow.dispatch(item,self.calls.append);self.assertEqual(len(self.calls),1)
    def test_two_connections_single_claim(self):
        item=self.submit();self.approve(item);other=ActiveFlow(self.root)
        try:self.flow.dispatch(item,lambda data:other.dispatch(item,self.calls.append));self.assertEqual(self.calls,[])
        finally:other.close()
    def test_runner_failure_no_retry(self):
        item=self.submit();self.approve(item)
        def broken(data):raise RuntimeError('double')
        with self.assertRaises(RuntimeError):self.flow.dispatch(item,broken)
        self.assertEqual(self.flow.status(item)['state'],'failed');self.assertFalse(self.flow.dispatch(item,self.calls.append)['runner_called'])
    def test_corruption_blocks(self):
        item=self.submit();self.approve(item)
        with self.flow.db:self.flow.db.execute('UPDATE flow31 SET payload=? WHERE id=?',(b'changed',item))
        with self.assertRaises(ValueError):self.flow.dispatch(item,self.calls.append)
        self.assertEqual(self.calls,[])
    def test_reopen_preserves_hold(self):
        item=self.submit();other=ActiveFlow(self.root)
        try:self.assertFalse(other.dispatch(item,self.calls.append)['runner_called'])
        finally:other.close()
    def test_dispatching_not_retried(self):
        item=self.submit()
        with self.flow.db:self.flow.db.execute("UPDATE flow31 SET state='dispatching' WHERE id=?",(item,))
        self.assertFalse(self.flow.dispatch(item,self.calls.append)['runner_called'])
    def test_oversize(self):
        with self.assertRaises(ValueError):self.flow.submit(b'x'*65537,lambda d:'no_match')
    def test_quota(self):
        for _ in range(100):self.submit()
        with self.assertRaises(ValueError):self.submit()
    def test_unknown(self):
        with self.assertRaises(ValueError):self.flow.restore_bytes('missing')
    def test_parent_symlink_refused(self):
        target=Path(self.temp.name)/'target';target.mkdir();link=Path(self.temp.name)/'link';link.symlink_to(target,target_is_directory=True)
        with self.assertRaises(ValueError):ActiveFlow(link/'new')
        self.assertFalse((target/'new').exists())
    def test_permissions(self):self.assertEqual(self.root.stat().st_mode & 0o777,0o700)
if __name__=='__main__':unittest.main()
