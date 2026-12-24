# SPDX-License-Identifier: MIT
import json, os, pathlib, sys, tempfile, threading, unittest, urllib.request, urllib.error
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'src'))
import nexctl, desktop
class DesktopTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.store=nexctl.Store(pathlib.Path(self.tmp.name)/'store'); self.api=desktop.API(self.store)
    def tearDown(self): self.tmp.cleanup()
    def test_edit_search_snapshot_restore(self):
        self.api.post('mkdir',{'path':'project'}); self.api.post('save',{'path':'project/test.txt','content':'authentication workflow','create':True}); self.api.post('index',{})
        self.assertEqual(self.api.get('search',{'q':['authentication']})[0]['path'],'project/test.txt')
        self.api.post('snapshot',{'name':'stable'}); self.api.post('save',{'path':'project/test.txt','content':'changed'});
        with self.assertRaises(ValueError): self.api.post('restore',{'name':'stable'})
        backup=self.api.post('restore',{'name':'stable','confirm':True})['previous_workspace_snapshot']; self.assertIn(backup,self.store.list_snapshots()); self.assertEqual(self.api.get('file',{'path':['project/test.txt']})['content'],'authentication workflow')
    def test_reject_escape_and_symlinks(self):
        secret=pathlib.Path(self.tmp.name)/'secret.txt'; secret.write_text('private'); (self.store.workspace/'link.txt').symlink_to(secret)
        for path in ['../secret.txt','/etc/passwd','link.txt','.hidden.txt','a//b.txt']:
            with self.subTest(path=path), self.assertRaises(ValueError): self.api.get('file',{'path':[path]})
        self.assertEqual(self.api.get('files',{})['files'],[])
    def test_create_no_overwrite(self):
        self.api.post('save',{'path':'a.txt','content':'first','create':True})
        with self.assertRaises(ValueError): self.api.post('save',{'path':'a.txt','content':'second','create':True})
        self.assertEqual((self.store.workspace/'a.txt').read_text(),'first')
    def test_tasks_validation(self):
        tasks=[{'text':'test','done':False}]; self.api.post('tasks',{'tasks':tasks}); self.assertEqual(self.api.get('tasks',{}),tasks)
        with self.assertRaises(ValueError): self.api.post('tasks',{'tasks':[{'text':'a','done':'yes'}]})
    def test_metrics_actual(self):
        h=self.api.get('health',{}); self.assertTrue(0<=h['memory_used_pct']<=100); self.assertIn('kernel',h); self.assertIn('history',h)
    def test_ai_advisory_only(self):
        with patch('desktop.nexctl.local_ask',return_value={'response':'test','executed_actions':[]}) as f:
            self.assertEqual(self.api.post('ask',{'model':'example','prompt':'hello','include_health':False})['executed_actions'],[]); f.assert_called_once_with('example','hello',False)
        with self.assertRaises(KeyError): self.api.post('shell',{'command':'id'})
        with self.assertRaises(ValueError): self.api.post('plan',{'operation':'shell'})
    def test_http_session_and_origin(self):
        server=desktop.Server(('127.0.0.1',0),self.api,'secret-token'); thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start(); base=f'http://127.0.0.1:{server.server_port}'
        try:
            for headers in [{},{'X-NexOS-Token':'wrong'},{'X-NexOS-Token':'secret-token','Origin':'https://external.invalid'}]:
                with self.assertRaises(urllib.error.HTTPError) as e: urllib.request.urlopen(urllib.request.Request(base+'/api/info',headers=headers))
                self.assertEqual(e.exception.code,403)
            with urllib.request.urlopen(urllib.request.Request(base+'/api/info',headers={'X-NexOS-Token':'secret-token'})) as f: self.assertEqual(json.load(f)['version'],nexctl.VERSION)
            with urllib.request.urlopen(base+'/') as f: self.assertIn(b'NexOS Desktop',f.read()); self.assertIn("script-src 'self'",f.headers['Content-Security-Policy'])
            def post(route, body, token='secret-token'):
                req=urllib.request.Request(base+'/api/'+route,data=json.dumps(body).encode(),headers={'X-NexOS-Token':token,'Content-Type':'application/json'},method='POST')
                with urllib.request.urlopen(req) as f: return json.load(f)
            with self.assertRaises(urllib.error.HTTPError) as e: post('save',{'path':'forbidden.txt','content':'bad','create':True},'bad')
            self.assertEqual(e.exception.code,403); self.assertFalse((self.store.workspace/'forbidden.txt').exists())
            self.assertEqual(post('save',{'path':'demo.txt','content':'private workflow','create':True})['saved'],'demo.txt')
            self.assertEqual(post('index',{})['indexed_files'],1)
            with urllib.request.urlopen(urllib.request.Request(base+'/api/search?q=workflow',headers={'X-NexOS-Token':'secret-token'})) as f: self.assertEqual(json.load(f)[0]['path'],'demo.txt')
            self.assertEqual(post('snapshot',{'name':'stable'})['snapshot'],'stable')
            with self.assertRaises(urllib.error.HTTPError) as e: post('restore',{'name':'stable'})
            self.assertEqual(e.exception.code,400)
            with self.assertRaises(urllib.error.HTTPError) as e: post('shell',{'command':'id'})
            self.assertEqual(e.exception.code,404)
        finally: server.shutdown(); server.server_close(); thread.join()
if __name__=='__main__': unittest.main()
