"""Política y transporte reales stdio; navegador real pendiente de la VM."""
import io,json,subprocess,sys,unittest
from pathlib import Path
import browser_host34 as h
class HostTests(unittest.TestCase):
    def test_controls(self):
        for path in h.ALLOW:self.assertEqual(h.decide({'path':path,'method':'GET'})['decision'],'allow')
    def test_sensitive_paths(self):
        for path in ('/submit','/download','/blocked','/control/../submit','https://example.com','/unknown'):
            self.assertEqual(h.decide({'path':path,'method':'GET'})['decision'],'deny')
    def test_methods(self):
        for method in ('POST','PUT','get',None):self.assertEqual(h.decide({'path':'/control','method':method})['decision'],'deny')
    def test_unknown_fields(self):
        for message in (None,[],{}, {'path':'/control','method':'GET','body':'private'}):self.assertEqual(h.decide(message)['decision'],'deny')
    def test_invalid_frames(self):
        for raw in (b'',b'x',h.HEADER.pack(1025),h.HEADER.pack(10)+b'x',h.HEADER.pack(1)+b'!'):
            with self.subTest(raw=raw),self.assertRaises(ValueError):h.serve(io.BytesIO(raw),io.BytesIO())
    def test_real_stdio(self):
        body=json.dumps({'path':'/blocked','method':'GET'}).encode()
        p=subprocess.run([sys.executable,'-I',str(Path(h.__file__).resolve())],input=h.HEADER.pack(len(body))+body,capture_output=True,timeout=3)
        self.assertEqual(p.returncode,0);self.assertEqual(p.stderr,b'')
        size=h.HEADER.unpack(p.stdout[:4])[0];self.assertEqual(size,len(p.stdout)-4)
        self.assertEqual(json.loads(p.stdout[4:])['decision'],'deny')
    def test_no_trust(self):self.assertFalse(h.decide({'path':'/','method':'GET'})['trust_auto_added'])
if __name__=='__main__':unittest.main()
