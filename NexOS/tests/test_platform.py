# SPDX-License-Identifier: MIT
import importlib.util
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile
from unittest.mock import patch
HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE/'src'))
sys.path.insert(0,str(HERE/'scripts'))
import nexctl
import desktop
import platform_services as ps
import private_data as pd
import release_signing as signing
CRYPTO=importlib.util.find_spec('cryptography') is not None

class PlatformTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name); self.store=nexctl.Store(self.root/'store'); self.api=desktop.API(self.store)
    def test_preferences(self):
        data=dict(ps.DEFAULT_PREFS,theme='contrast',reduced_motion=True)
        self.assertEqual(self.api.post('preferences',data),data)
        self.assertEqual(self.api.get('preferences',{}),data)
        for bad in [dict(data,profile=[]),dict(data,text_size='x'),dict(data,reduced_motion=1)]:
            with self.assertRaises(ValueError): self.api.post('preferences',bad)
    def test_approved_workflow(self):
        (self.store.workspace/'test.md').write_text('private authentication')
        steps=['snapshot','index']; self.api.post('workflow-save',{'name':'maintenance','steps':steps})
        with self.assertRaises(ValueError): self.api.post('workflow-run',{'name':'maintenance','steps':steps})
        with self.assertRaises(ValueError): self.api.post('workflow-run',{'name':'maintenance','steps':['index'],'confirm':True})
        with self.assertRaises(ValueError): self.api.post('workflow-save',{'name':'bad','steps':['shell']})
        result=self.api.post('workflow-run',{'name':'maintenance','steps':steps,'confirm':True})
        self.assertTrue(result['success']); self.assertEqual(len(self.store.list_snapshots()),1)
        self.assertEqual(self.store.search('authentication')[0]['path'],'test.md')
    def test_workflow_stop(self):
        ps.save_workflow(self.store,'test',['index','snapshot'])
        with patch.object(self.store,'rebuild_index',side_effect=ValueError('simulated')):
            result=ps.run_workflow(self.store,'test',['index','snapshot'],True)
        self.assertFalse(result['success']); self.assertEqual(len(result['steps']),1); self.assertEqual(self.store.list_snapshots(),[])
    def test_forecast(self):
        self.assertEqual(ps.forecast(self.store)['status'],'insufficient_history')
        for i in range(7): ps.sample(self.store,{'root_free_pct':60-i*2,'memory_available_pct':60,'load_1m':1},timestamp=3600*5*i)
        forecast=ps.forecast(self.store); self.assertEqual(forecast['status'],'trend_available'); self.assertGreater(forecast['change_pct_points_per_day'],0); self.assertGreater(forecast['days_to_90_pct'],0)
    def test_project(self):
        image='docker.io/library/python@sha256:'+'a'*64
        with self.assertRaises(ValueError): ps.create_project(self.store,'bad','python','python:latest')
        r=ps.create_project(self.store,'demo','python',image)
        self.assertEqual(r['manifest']['image'],image); self.assertTrue((self.store.workspace/'demo'/'main.py').exists())
        self.assertEqual(ps.project_manifest(self.store,'demo')[1]['command'],['python3','main.py'])
        with self.assertRaises(ValueError): ps.create_project(self.store,'demo','python',image)
    def test_semantic_consent_and_ranking(self):
        (self.store.workspace/'alpha.md').write_text('first'); (self.store.workspace/'beta.md').write_text('second')
        with patch.object(ps,'local_embed',return_value=[[1,0],[0,1],[1,0]]) as model:
            with self.assertRaises(ValueError): ps.semantic_search(self.store,'query','demo',False)
            model.assert_not_called()
            r=ps.semantic_search(self.store,'query','demo',True)
        self.assertEqual(r['results'][0]['path'],'beta.md')
    def test_app_launch_policy(self):
        with patch.object(ps.subprocess,'Popen') as launch:
            with self.assertRaises(ValueError): ps.launch(self.store,'terminal',False)
            with self.assertRaises(ValueError): ps.launch(self.store,'unknown',True)
            launch.assert_not_called()

@unittest.skipUnless(CRYPTO,'python3-cryptography required')
class CryptoTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name);self.store=nexctl.Store(self.root/'store');self.pw='test-only-passphrase-12345'
    def test_vault(self):
        pd.vault_action(self.store,'set',self.pw,'sample','secret value')
        self.assertNotIn(b'secret value',(self.store.home/'vault.enc').read_bytes()); self.assertEqual(pd.vault_action(self.store,'get',self.pw,'sample'),'secret value')
        with self.assertRaises(ValueError): pd.vault_action(self.store,'list','wrong-password-1234')
        self.assertNotIn('sample',self.store.events.read_text());pd.vault_action(self.store,'delete',self.pw,'sample');self.assertEqual(pd.vault_action(self.store,'list',self.pw),[])
    def test_transfer(self):
        (self.store.workspace/'note.txt').write_text('private note'); (self.store.workspace/'empty').mkdir()
        dest=self.root/'backup.nxb'; pd.export_bundle(self.store,dest,self.pw);self.assertNotIn(b'private note',dest.read_bytes())
        pd.import_bundle(self.store,dest,'copy',self.pw); self.assertEqual((self.store.workspace/'copy/note.txt').read_text(),'private note');self.assertTrue((self.store.workspace/'copy/empty').is_dir())
        with self.assertRaises(ValueError): pd.import_bundle(self.store,dest,'copy',self.pw)
    def test_malicious_transfer_path(self):
        raw=io.BytesIO()
        with zipfile.ZipFile(raw,'w') as z:z.writestr('../escape','bad')
        dest=self.root/'invalid.nxb';dest.write_bytes(pd.encrypt(raw.getvalue(),self.pw,'workspace'))
        with self.assertRaises(ValueError): pd.import_bundle(self.store,dest,'bad',self.pw)
        self.assertFalse((self.store.workspace/'bad').exists());self.assertFalse((self.root/'escape').exists())
    def test_release_signature(self):
        private=self.root/'private';public=self.root/'public'; signing.generate(private,public)
        folder=self.root/'release';folder.mkdir(); manifest=folder/'manifest.json';manifest.write_text('example');signing.sign(folder,private);signing.verify(folder,public)
        manifest.write_text('tampered');
        with self.assertRaises(ValueError): signing.verify(folder,public)
