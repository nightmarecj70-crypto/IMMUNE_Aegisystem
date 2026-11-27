"""Contrastes del protocolo y limpieza; no sustituyen prueba del kernel."""
import errno, unittest
from unittest.mock import Mock, patch
from immune_local import fanotify_lab as f

def row(fd=8,pid=90,mask=f.FAN_OPEN_PERM,version=3,length=24,metadata=24):
    return f.META.pack(length,version,0,metadata,mask,fd,pid)

class ProtocolTests(unittest.TestCase):
    def test_exact_event(self):self.assertEqual(f.parse_events(row())[0]['pid'],90)
    def test_two_descriptors(self):self.assertEqual(len(f.parse_events(row()+row(fd=9))),2)
    def test_bad_buffers(self):
        for raw in (b'',b'x',row()+b'x',b'x'*4097,None):
            with self.subTest(raw=str(raw)[:30]),self.assertRaises(ValueError):f.parse_events(raw)
    def test_unsupported_metadata(self):
        for kw in ({'version':2},{'length':0},{'metadata':23},{'mask':f.FAN_Q_OVERFLOW},{'fd':-1},{'pid':0},{'mask':1}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):f.parse_events(row(**kw))
    def test_duplicate_descriptor_rejected(self):
        with self.assertRaises(ValueError):f.parse_events(row()+row())
    def test_exact_allow(self):self.assertEqual(f.permission({'pid':90},90,f.CONTENT,True),f.FAN_ALLOW)
    def test_unknown_or_unapproved_denied(self):
        for pid,content,allow in ((91,f.CONTENT,True),(90,b'changed',True),(90,f.CONTENT,False),(90,f.CONTENT,1)):
            self.assertEqual(f.permission({'pid':pid},90,content,allow),f.FAN_DENY)
    def test_response(self):
        w=f.Fanotify.__new__(f.Fanotify);w.fd=5
        with patch.object(f.os,'write',return_value=8) as write:
            w.respond({'fd':8},f.FAN_DENY);write.assert_called_once_with(5,f.RESPONSE.pack(8,2))
    def test_short_response(self):
        w=f.Fanotify.__new__(f.Fanotify);w.fd=5
        with patch.object(f.os,'write',return_value=0),self.assertRaises(OSError):w.respond({'fd':8},1)
    def test_invalid_response(self):
        w=f.Fanotify.__new__(f.Fanotify);w.fd=5
        with self.assertRaises(ValueError):w.respond({'fd':8},9)
    def test_close_idempotent(self):
        w=f.Fanotify.__new__(f.Fanotify);w.fd=5
        with patch.object(f.os,'close') as close:w.close();w.close();close.assert_called_once_with(5)
    def test_cleanup_even_if_child_cleanup_fails(self):
        watcher=Mock();watcher.observe.side_effect=ValueError('inconclusive')
        child=Mock();child.poll.return_value=None;child.communicate.side_effect=TimeoutError('cleanup')
        with patch.object(f,'Fanotify',return_value=watcher),patch.object(f.subprocess,'Popen',return_value=child),self.assertRaises(TimeoutError):
            f.run_case('/fixed',Mock(),False)
        child.kill.assert_called_once();watcher.close.assert_called_once()
    def test_root_consumer_refused(self):
        with patch.object(f.os,'getuid',return_value=0),patch.object(f.pwd,'getpwnam',return_value=Mock(pw_uid=0)),self.assertRaises(ValueError):f.run_lab('root')
    def test_nonroot_controller_refused(self):
        with patch.object(f.os,'getuid',return_value=1000),self.assertRaises(ValueError):f.run_lab('operator')

if __name__=='__main__':unittest.main()
