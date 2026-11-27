"""Panel local: lectura acotada, autenticación y ausencia de acciones de escritura."""
import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from immune_local.local_panel import create_server, snapshot, read_report, report_root, MAX_REPORT_BYTES

class PanelTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
    def tearDown(self):self.temp.cleanup()
    def report(self,data):
        path=self.root/'report.json';path.write_text(json.dumps(data));return path
    def test_empty(self):self.assertEqual(snapshot(self.root)['reports'],[])
    def test_report_summary(self):
        self.report({'stage':'test','status':'completed','review':'private quote'})
        evidence=snapshot(self.root)['reports'][0]['evidence']
        self.assertEqual(evidence['stage'],'test');self.assertNotIn('review',evidence)
    def test_invalid_json(self):
        (self.root/'report.json').write_text('broken')
        self.assertEqual(snapshot(self.root)['read_errors'],1)
    def test_array_rejected(self):
        with self.assertRaises(ValueError):read_report(self.report([]))
    def test_oversize(self):
        path=self.root/'report.json';path.write_bytes(b' '* (MAX_REPORT_BYTES+1))
        with self.assertRaises(ValueError):read_report(path)
    def test_file_link_rejected(self):
        path=self.report({});link=self.root/'link';link.symlink_to(path)
        with self.assertRaises(OSError):read_report(link)
    def test_directory_link_rejected(self):
        link=self.root/'link';link.symlink_to(self.root,target_is_directory=True)
        with self.assertRaises(ValueError):report_root(link)
    def test_missing_root(self):
        with self.assertRaises(ValueError):snapshot(self.root/'missing')
    def test_read_only(self):
        path=self.report({'stage':'test'});before=path.read_bytes();snapshot(self.root)
        self.assertEqual(path.read_bytes(),before)
    def test_nested(self):
        sub=self.root/'job';sub.mkdir();(sub/'report.json').write_text('{}')
        self.assertEqual(snapshot(self.root)['reports'][0]['report'],'job/report.json')
    def test_other_json_not_read(self):
        (self.root/'config.json').write_text('{"token":"secret"}')
        self.assertEqual(snapshot(self.root)['reports'],[])
    def test_max_reports(self):
        for index in range(25):
            sub=self.root/str(index);sub.mkdir();(sub/'report.json').write_text('{}')
        self.assertEqual(len(snapshot(self.root)['reports']),20)

class HTTPTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.server,self.token=create_server(self.root,0)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        self.port=self.server.server_port
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join();self.temp.cleanup()
    def request(self,path='/api/status',headers=None,method='GET'):
        conn=http.client.HTTPConnection('127.0.0.1',self.port,timeout=3)
        conn.request(method,path,headers=headers or {});response=conn.getresponse()
        result=(response.status,dict(response.getheaders()),response.read());conn.close();return result
    def test_bind_local_only(self):self.assertEqual(self.server.server_address[0],'127.0.0.1')
    def test_page_without_secret(self):
        status,headers,body=self.request('/')
        self.assertEqual(status,200);self.assertNotIn(self.token.encode(),body)
        self.assertEqual(headers['Cache-Control'],'no-store')
    def test_api_requires_token(self):self.assertEqual(self.request()[0],401)
    def test_wrong_token(self):self.assertEqual(self.request(headers={'X-Immune-Token':'wrong'})[0],401)
    def test_authorized_api(self):
        status,_,body=self.request(headers={'X-Immune-Token':self.token})
        self.assertEqual(status,200);self.assertTrue(json.loads(body)['read_only'])
    def test_host_rejected(self):
        self.assertEqual(self.request(headers={'Host':'evil.example','X-Immune-Token':self.token})[0],403)
    def test_origin_rejected(self):
        self.assertEqual(self.request(headers={'Origin':'https://evil.example','X-Immune-Token':self.token})[0],403)
    def test_same_origin_allowed(self):
        self.assertEqual(self.request(headers={'Origin':'http://127.0.0.1:'+str(self.port),'X-Immune-Token':self.token})[0],200)
    def test_post_refused(self):self.assertEqual(self.request(method='POST')[0],405)
    def test_path_traversal_refused(self):self.assertEqual(self.request('/../../etc/passwd')[0],404)
    def test_token_in_url_not_accepted(self):self.assertEqual(self.request('/api/status?token='+self.token)[0],404)
    def test_untrusted_html_not_inserted(self):
        (self.root/'report.json').write_text(json.dumps({'status':'<script>alert(1)</script>'}))
        _,_,body=self.request('/')
        self.assertIn(b'pre.textContent=',body);self.assertNotIn(b'<script>alert(1)</script>',body)
    def test_tokens_change_each_session(self):
        other,token=create_server(self.root,0)
        try:self.assertNotEqual(token,self.token)
        finally:other.server_close()

if __name__=='__main__':unittest.main()
