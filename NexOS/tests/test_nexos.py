# SPDX-License-Identifier: MIT
import importlib.util, json, os, pathlib, subprocess, sys, tempfile, unittest
from unittest.mock import patch
P=pathlib.Path
HERE=P(__file__).resolve().parent.parent
sys.path.insert(0,str(HERE/"src"))
spec=importlib.util.spec_from_file_location("nexctl", HERE/"src/nexctl.py")
nex=importlib.util.module_from_spec(spec); spec.loader.exec_module(nex)

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store=nex.Store(P(self.tmp.name)/"store")
    def test_health(self):
        data=nex.health()
        self.assertGreater(data["cpu_count"],0)
        self.assertGreaterEqual(data["memory_available_pct"],0)
        self.assertLessEqual(data["memory_available_pct"],100)
        self.assertIn("warnings",data)
    def test_index_search_and_privacy(self):
        w=self.store.workspace
        (w/"auth.java").write_text("OAuth authentication roles access")
        (w/"other.md").write_text("Gardening vegetables")
        (w/".secret.txt").write_text("uniqueprivateword")
        (w/"link.txt").symlink_to("/etc/passwd")
        (w/"binary.txt").write_bytes(b"bad\x00binary")
        self.assertEqual(self.store.rebuild_index()["indexed_files"],2)
        self.assertEqual(self.store.search("authentication")[0]["path"],"auth.java")
        self.assertEqual(self.store.search("uniqueprivateword"),[])
        self.assertEqual(self.store.search("root"),[])
        self.assertEqual(self.store.search('"; DROP TABLE files; --'),[])
    def test_snapshot_restore_and_preservation(self):
        w=self.store.workspace
        (w/"notes.txt").write_text("original")
        self.store.snapshot("v1")
        (w/"notes.txt").write_text("modified")
        (w/"new.txt").write_text("new")
        self.store.rebuild_index()
        result=self.store.restore("v1")
        self.assertEqual((w/"notes.txt").read_text(),"original")
        self.assertFalse((w/"new.txt").exists())
        self.assertFalse(self.store.index.exists())
        backup=self.store.snapshots/result["previous_workspace_snapshot"]/"files"
        self.assertEqual((backup/"notes.txt").read_text(),"modified")
        self.assertEqual((backup/"new.txt").read_text(),"new")
    def test_snapshot_rejects_symlinks_and_bad_names(self):
        with self.assertRaises(ValueError): self.store.snapshot("../escape")
        (self.store.workspace/"unsafe").symlink_to("/etc")
        with self.assertRaises(ValueError): self.store.snapshot("bad")
        self.assertEqual(self.store.list_snapshots(),[])
    def test_duplicate_snapshot_rejected(self):
        self.store.snapshot("stable")
        with self.assertRaises(ValueError): self.store.snapshot("stable")
    def test_corrupt_index_quarantine(self):
        (self.store.workspace/"one.md").write_text("recover me")
        self.store.index.write_bytes(b"corrupt")
        r=self.store.recover()
        self.assertEqual(P(r["quarantined"]).read_bytes(),b"corrupt")
        self.assertEqual(self.store.search("recover")[0]["path"],"one.md")
        self.assertEqual(self.store.recover(),{"index":"healthy"})
    def test_monitor_event_transition(self):
        with patch.object(nex,"health",return_value={"warnings":[],"root_free_pct":50,"memory_available_pct":50,"load_1m":1}):
            self.store.monitor_once(); self.store.monitor_once()
        with patch.object(nex,"health",return_value={"warnings":["disk-space-low"],"root_free_pct":5,"memory_available_pct":50,"load_1m":1}):
            self.store.monitor_once()
        events=[json.loads(x) for x in self.store.events.read_text().splitlines()]
        self.assertEqual(len(events),2)
        self.assertEqual(events[-1]["warnings"],["disk-space-low"])
    def test_sandbox_no_unsafe_fallback(self):
        with patch.object(nex.shutil,"which",return_value=None), patch.object(nex.subprocess,"run") as run:
            with self.assertRaises(RuntimeError): self.store.sandbox(["id"])
            run.assert_not_called()
    def test_sandbox_plan(self):
        with patch.object(nex.shutil,"which",return_value="/usr/bin/bwrap"), patch.object(nex.subprocess,"run") as run:
            run.return_value.returncode=23
            self.assertEqual(self.store.sandbox(["id"]),23)
            cmd=run.call_args.args[0]
            self.assertIn("--unshare-all",cmd); self.assertIn("--cap-drop",cmd)
            self.assertIn("--clearenv",cmd); self.assertIn("--ro-bind",cmd)
            self.assertEqual(cmd[-2:],["--","id"])
            self.assertNotIn("--share-net",cmd)
    def test_restore_requires_confirmation(self):
        env=dict(os.environ,NEXOS_HOME=str(self.store.home))
        r=subprocess.run([sys.executable,"-S",str(HERE/"src/nexctl.py"),"restore","v1"],env=env,capture_output=True,text=True)
        self.assertNotEqual(r.returncode,0)
        self.assertIn("--yes",r.stderr)
    def test_private_store(self):
        path=P(self.tmp.name)/"public"; path.mkdir(mode=0o755)
        with self.assertRaises(ValueError): nex.Store(path)

class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.out=P(self.tmp.name)
    def cmd(self,*args,ok=True):
        res=subprocess.run([sys.executable,"-S",str(HERE/"scripts/releases.py"),*args],
          env=dict(os.environ,NEXOS_OUT=str(self.out)),capture_output=True,text=True)
        if ok: self.assertEqual(res.returncode,0,res.stderr)
        else: self.assertNotEqual(res.returncode,0,res.stdout)
        return res
    def stage(self,name,data):
        (self.out/"bzImage").write_bytes(data)
        (self.out/"rootfs.ext4").write_bytes(b"rootfs")
        self.cmd("stage",name)
    def test_release_switch_and_rollback(self):
        self.stage("v1",b"kernel 1"); self.cmd("activate","v1")
        self.stage("v2",b"kernel 2"); self.cmd("activate","v2")
        s=json.loads(self.cmd("status").stdout)
        self.assertEqual(s,{"active":"v2","previous":"v1","signature_required":False})
        self.cmd("rollback")
        self.assertEqual(json.loads(self.cmd("status").stdout)["active"],"v1")
    def test_corruption_prevents_activation(self):
        self.stage("v1",b"kernel 1")
        path=self.out/"releases/v1/bzImage"; path.chmod(0o600); path.write_bytes(b"tampered")
        self.cmd("activate","v1",ok=False)
        self.assertIsNone(json.loads(self.cmd("status").stdout)["active"])
    def test_traversal_rejected(self):
        self.cmd("stage","../escape",ok=False)
    def test_duplicate_release_rejected(self):
        self.stage("v1",b"kernel 1")
        self.cmd("stage","v1",ok=False)

if __name__=="__main__": unittest.main()
