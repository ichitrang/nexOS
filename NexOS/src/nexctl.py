#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""NexOS Core: local, unprivileged workspace and system control plane."""
import argparse
import contextlib
import ctypes
import datetime as dt
import errno
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import stat
import subprocess
import sys
import tempfile
import time
import urllib.request
import uuid

VERSION = "0.3.0"
MAX_FILE = 1024 * 1024
MAX_TREE = 512 * 1024 * 1024
MAX_FILES = 10000
TEXT = {".txt", ".md", ".rst", ".py", ".java", ".rs", ".c", ".h", ".cpp",
        ".js", ".ts", ".html", ".css", ".json", ".yaml", ".yml", ".sql", ".csv"}
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")

def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()

def atomic_json(path, value):
    path = Path(path)
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
        dfd = os.open(path.parent, os.O_DIRECTORY)
        try: os.fsync(dfd)
        finally: os.close(dfd)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default

def health():
    result = {"at": now(), "kernel": os.uname().release, "architecture": os.uname().machine,
              "cpu_count": os.cpu_count(), "load_1m": round(os.getloadavg()[0], 2)}
    mem = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        key, value = line.split(":", 1)
        if key in ("MemTotal", "MemAvailable"):
            mem[key] = int(value.split()[0])
    result["memory_available_pct"] = round(100 * mem["MemAvailable"] / mem["MemTotal"], 1)
    disk = shutil.disk_usage("/")
    result["root_free_pct"] = round(100 * disk.free / disk.total, 1)
    result["root_free_bytes"] = disk.free
    result["uptime_seconds"] = float(Path("/proc/uptime").read_text().split()[0])
    warnings = []
    if result["memory_available_pct"] < 10: warnings.append("memory-pressure")
    if result["root_free_pct"] < 10: warnings.append("disk-space-low")
    if result["cpu_count"] and result["load_1m"] > 2 * result["cpu_count"]:
        warnings.append("high-load")
    result["warnings"] = warnings
    return result

def valid_name(name):
    if not NAME.fullmatch(name):
        raise ValueError("Snapshot name: 1-64 ASCII letters, digits, dot, underscore or hyphen; start alphanumeric.")
    return name

def walk_files(root, *, strict=False):
    """No intentional symlink traversal. Not a security boundary against same-UID races."""
    count = 0
    total = 0
    for directory, dirs, files in os.walk(root, followlinks=False):
        dirs.sort()
        files.sort()
        for name in list(dirs):
            p = Path(directory) / name
            if p.is_symlink():
                if strict: raise ValueError(f"Symlink not supported in snapshot: {p.relative_to(root)}")
                dirs.remove(name)
            elif not strict and name.startswith("."):
                dirs.remove(name)
        for name in files:
            p = Path(directory) / name
            s = p.lstat()
            if not stat.S_ISREG(s.st_mode):
                if strict: raise ValueError(f"Non-regular file in workspace: {p.relative_to(root)}")
                continue
            count += 1
            total += s.st_size
            if count > MAX_FILES or total > MAX_TREE:
                raise ValueError("Workspace exceeds prototype limit (10,000 files / 512 MiB).")
            if strict or (not name.startswith(".") and p.suffix.lower() in TEXT and s.st_size <= MAX_FILE):
                yield p

def copy_workspace(src, dst):
    if src.is_symlink() or not src.is_dir():
        raise ValueError("Workspace must be a real directory.")
    # Validate before copying; requires a quiescent workspace.
    list(walk_files(src, strict=True))
    shutil.copytree(src, dst, symlinks=True)
    list(walk_files(dst, strict=True))

def exchange(a, b):
    """Linux renameat2(RENAME_EXCHANGE): atomic namespace swap, or fail closed."""
    libc = ctypes.CDLL(None, use_errno=True)
    fn = getattr(libc, "renameat2", None)
    if fn is None:
        raise RuntimeError("renameat2 unavailable; no workspace changes made.")
    fn.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    fn.restype = ctypes.c_int
    if fn(-100, os.fsencode(a), -100, os.fsencode(b), 2) != 0:
        error = ctypes.get_errno()
        raise OSError(error, f"Atomic workspace exchange failed: {os.strerror(error)}")
    fd = os.open(a.parent, os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)

class Store:
    def __init__(self, path=None):
        default = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "nexos"
        self.home = Path(path or os.environ.get("NEXOS_HOME", default)).expanduser().absolute()
        self.home.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self.home.is_symlink() or self.home.stat().st_uid != os.getuid():
            raise ValueError("NexOS home must be a real directory owned by the current user.")
        if self.home.stat().st_mode & 0o077:
            raise ValueError("NexOS home must be private (chmod 700).")
        self.workspace = self.home / "workspace"
        self.snapshots = self.home / "snapshots"
        for d in (self.workspace, self.snapshots):
            d.mkdir(mode=0o700, exist_ok=True)
            if d.is_symlink() or not d.is_dir():
                raise ValueError(f"Unsafe directory: {d}")
        self.index = self.home / "index.sqlite3"
        self.events = self.home / "events.jsonl"

    @contextlib.contextmanager
    def lock(self):
        fd = os.open(self.home / ".lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            os.close(fd)

    def log(self, event, **fields):
        row = json.dumps({"at": now(), "event": event, **fields}, ensure_ascii=False) + "\n"
        fd = os.open(self.events, os.O_APPEND | os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        try:
            os.write(fd, row.encode())
        finally:
            os.close(fd)

    def snapshot(self, name):
        name = valid_name(name)
        target = self.snapshots / name
        if target.exists() or target.is_symlink():
            raise ValueError("Snapshot already exists.")
        tmp = Path(tempfile.mkdtemp(prefix=".snapshot-", dir=self.snapshots))
        try:
            copy_workspace(self.workspace, tmp / "files")
            atomic_json(tmp / "metadata.json", {"name": name, "created": now()})
            os.rename(tmp, target)
        finally:
            if tmp.exists(): shutil.rmtree(tmp)
        self.log("snapshot.created", name=name)
        return {"snapshot": name}

    def list_snapshots(self):
        return sorted(x.name for x in self.snapshots.iterdir()
                      if x.is_dir() and not x.is_symlink() and NAME.fullmatch(x.name)
                      and (x / "metadata.json").is_file())

    def restore(self, name):
        name = valid_name(name)
        source = self.snapshots / name
        if source.is_symlink() or not source.is_dir() or name not in self.list_snapshots():
            raise ValueError("Unknown snapshot.")
        backup = "before-restore-" + uuid.uuid4().hex[:12]
        self.snapshot(backup)
        tmp = Path(tempfile.mkdtemp(prefix=".restore-", dir=self.home))
        try:
            staged = tmp / "files"
            copy_workspace(source / "files", staged)
            exchange(self.workspace, staged)
            # Derived index is stale: discard, not user data.
            if self.index.exists(): self.index.unlink()
            self.log("snapshot.restored", name=name, backup=backup)
        finally:
            shutil.rmtree(tmp)
        return {"restored": name, "previous_workspace_snapshot": backup,
                "next": "Run nexctl index to refresh search."}

    def rebuild_index(self):
        fd, tmp = tempfile.mkstemp(prefix=".index-", dir=self.home)
        os.close(fd)
        count = 0
        try:
            with contextlib.closing(sqlite3.connect(tmp)) as db:
                db.execute("CREATE VIRTUAL TABLE files USING fts5(path UNINDEXED, body)")
                for path in walk_files(self.workspace):
                    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
                    with os.fdopen(fd, "rb") as f:
                        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode): continue
                        raw = f.read(MAX_FILE + 1)
                    if len(raw) > MAX_FILE or b"\x00" in raw: continue
                    try: body = raw.decode("utf-8")
                    except UnicodeDecodeError: continue
                    db.execute("INSERT INTO files(path, body) VALUES (?, ?)",
                               (path.relative_to(self.workspace).as_posix(), body))
                    count += 1
                db.commit()
                if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                    raise RuntimeError("Index integrity check failed.")
            os.replace(tmp, self.index)
        finally:
            if os.path.exists(tmp): os.unlink(tmp)
        self.log("index.rebuilt", files=count)
        return {"indexed_files": count, "scope": str(self.workspace), "engine": "SQLite FTS5"}

    def search(self, query):
        tokens = re.findall(r"\w+", query, flags=re.UNICODE)[:24]
        if not tokens: raise ValueError("Search requires at least one word.")
        if not self.index.is_file(): raise ValueError("No index. Run nexctl index.")
        expr = " OR ".join('"' + token + '"' for token in tokens)
        with contextlib.closing(sqlite3.connect(self.index.as_uri() + "?mode=ro", uri=True)) as db:
            rows = db.execute("SELECT path, snippet(files,1,'[',']',' ... ',14) "
                              "FROM files WHERE files MATCH ? ORDER BY bm25(files) LIMIT 20", (expr,))
            return [{"path": p, "excerpt": s} for p, s in rows]

    def recover(self):
        quarantined = None
        if self.index.exists():
            try:
                with contextlib.closing(sqlite3.connect(self.index.as_uri()+"?mode=ro", uri=True)) as db:
                    ok = db.execute("PRAGMA quick_check").fetchone()[0] == "ok"
                    db.execute("SELECT count(*) FROM files").fetchone()
            except sqlite3.DatabaseError:
                ok = False
            if ok: return {"index": "healthy"}
            quarantined = self.home / ("index-quarantine-" + uuid.uuid4().hex + ".sqlite3")
            os.rename(self.index, quarantined)
        result = self.rebuild_index()
        result["quarantined"] = str(quarantined) if quarantined else None
        self.log("index.recovered", quarantined=result["quarantined"])
        return result

    def monitor_once(self):
        current = health()
        import platform_services
        platform_services.sample(self, current)
        previous = read_json(self.home / "health.json", {})
        atomic_json(self.home / "health.json", current)
        if previous.get("warnings") != current["warnings"]:
            self.log("health.changed", warnings=current["warnings"])
        return current

    def sandbox(self, argv):
        if not argv: raise ValueError("Provide a command after --.")
        bwrap = shutil.which("bwrap")
        if not bwrap: raise RuntimeError("bubblewrap is required. No command was executed.")
        cmd = [bwrap, "--unshare-all", "--die-with-parent", "--new-session",
               "--cap-drop", "ALL", "--clearenv", "--setenv", "PATH", "/usr/bin:/bin",
               "--setenv", "HOME", "/tmp", "--setenv", "LANG", "C.UTF-8",
               "--ro-bind", "/usr", "/usr"]
        for path in ("/bin", "/sbin", "/lib", "/lib64", "/lib32", "/libx32"):
            if os.path.islink(path):
                cmd += ["--symlink", os.readlink(path), path]
            elif os.path.isdir(path):
                cmd += ["--ro-bind", path, path]
        cmd += ["--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
                "--ro-bind", str(self.workspace), "/workspace", "--chdir", "/workspace",
                "--", *argv]
        self.log("sandbox.requested", executable=argv[0])
        return subprocess.run(cmd, check=False).returncode

def local_ask(model, prompt, include_health=False):
    if not model or not prompt or len(prompt) > 16000:
        raise ValueError("Specify a local model and a prompt of at most 16,000 characters.")
    if include_health:
        prompt += "\n\nUser-authorized local health summary:\n" + json.dumps(health())
    req = urllib.request.Request("http://127.0.0.1:11434/api/generate",
                                 data=json.dumps({"model": model, "prompt": prompt, "stream": False}).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            raise RuntimeError("Local AI redirect blocked.")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    with opener.open(req, timeout=120) as res:
        data = res.read(2*1024*1024 + 1)
        if len(data) > 2*1024*1024: raise ValueError("AI response too large.")
    output = json.loads(data)
    if "response" not in output: raise ValueError("Unexpected local model response.")
    return {"model": model, "response": output["response"], "executed_actions": []}

def cli(argv=None):
    parser = argparse.ArgumentParser(prog="nexctl", description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("init", "status", "index", "recover", "snapshots"):
        sub.add_parser(name)
    p = sub.add_parser("search"); p.add_argument("query")
    p = sub.add_parser("snapshot"); p.add_argument("name")
    p = sub.add_parser("restore"); p.add_argument("name"); p.add_argument("--yes", action="store_true")
    p = sub.add_parser("monitor"); p.add_argument("--interval", type=int, default=30); p.add_argument("--once", action="store_true")
    p = sub.add_parser("sandbox"); p.add_argument("argv", nargs=argparse.REMAINDER)
    p = sub.add_parser("ask"); p.add_argument("--model", required=True); p.add_argument("--include-health", action="store_true"); p.add_argument("prompt")
    p = sub.add_parser("plan"); p.add_argument("operation", choices=["status","index","recover","snapshot","search"])
    args = parser.parse_args(argv)
    if args.command == "status": result = health()
    elif args.command == "ask": result = local_ask(args.model, args.prompt, args.include_health)
    elif args.command == "plan":
        result = {"operation": args.operation, "executed": False,
                  "approval_required": True, "command": ["nexctl", args.operation],
                  "note": "Preview only; supply any required arguments manually."}
    else:
        store = Store()
        if args.command == "sandbox":
            argv = args.argv[1:] if args.argv[:1] == ["--"] else args.argv
            return store.sandbox(argv)
        if args.command == "monitor":
            if args.interval < 5: raise ValueError("Interval must be at least 5 seconds.")
            while True:
                with store.lock(): result = store.monitor_once()
                if args.once: break
                time.sleep(args.interval)
        else:
            with store.lock():
                if args.command == "init": result = {"home": str(store.home), "workspace": str(store.workspace)}
                elif args.command == "index": result = store.rebuild_index()
                elif args.command == "search": result = store.search(args.query)
                elif args.command == "snapshot": result = store.snapshot(args.name)
                elif args.command == "snapshots": result = store.list_snapshots()
                elif args.command == "restore":
                    if not args.yes: raise ValueError("Restore replaces workspace contents; use --yes after reviewing the snapshot.")
                    result = store.restore(args.name)
                elif args.command == "recover": result = store.recover()
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0

if __name__ == "__main__":
    try:
        sys.exit(cli())
    except KeyboardInterrupt:
        sys.exit(130)
    except (OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
        print(f"nexctl: {exc}", file=sys.stderr)
        sys.exit(1)
