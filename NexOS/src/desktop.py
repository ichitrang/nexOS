#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""NexOS desktop control center. Local, capability-token protected, unprivileged."""
import argparse
import contextlib
import datetime as dt
import hmac
import http.server
import json
import mimetypes
import os
from pathlib import Path, PurePosixPath
import re
import secrets
import shutil
import sqlite3
import stat
import subprocess
import threading
import time
import urllib.parse
import webbrowser

import nexctl
import platform_services as ps

WEB = Path(__file__).resolve().parent / 'web'
MAX_BODY = 1024 * 1024 + 4096


def text_field(data, key, limit=200, default=None):
    val = data.get(key, default)
    if not isinstance(val, str) or len(val) > limit or '\x00' in val:
        raise ValueError(f'Invalid {key}')
    return val


def workspace_path(store, relative, *, new=False):
    # Refuse symlinks at every component; local same-UID race protection is not guaranteed.
    p = PurePosixPath(relative)
    if not relative or p.is_absolute() or '\\' in relative or any(x in ('..', '.') or x.startswith('.') for x in relative.split('/')) or any(not x for x in relative.split('/')):
        raise ValueError('Use a visible relative workspace path.')
    dest = store.workspace
    for i, part in enumerate(p.parts):
        dest = dest / part
        if dest.is_symlink(): raise ValueError('Symlinks are not supported.')
        if i < len(p.parts)-1 and not dest.is_dir(): raise ValueError('Parent directory does not exist.')
    if not new and not dest.exists(): raise ValueError('Workspace item does not exist.')
    return dest


def list_workspace(store):
    rows = []
    for root, dirs, files in os.walk(store.workspace, followlinks=False):
        dirs[:] = sorted(d for d in dirs if not d.startswith('.') and not (Path(root)/d).is_symlink())
        for name in dirs + sorted(files):
            p = Path(root) / name
            if name.startswith('.') or p.is_symlink(): continue
            s = p.lstat()
            if not (stat.S_ISDIR(s.st_mode) or stat.S_ISREG(s.st_mode)): continue
            rows.append(dict(path=p.relative_to(store.workspace).as_posix(), directory=stat.S_ISDIR(s.st_mode), size=s.st_size, modified=dt.datetime.fromtimestamp(s.st_mtime, dt.timezone.utc).isoformat(), editable=p.suffix.lower() in nexctl.TEXT))
            if len(rows) >= 2000: return {'files':rows,'truncated':True}
    return {'files':rows,'truncated':False}


def read_file(store, relative):
    p = workspace_path(store, relative)
    if p.suffix.lower() not in nexctl.TEXT: raise ValueError('Only supported text files can be opened.')
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode): raise ValueError('Not a regular file.')
        raw = f.read(nexctl.MAX_FILE+1)
    if len(raw) > nexctl.MAX_FILE or b'\x00' in raw: raise ValueError('File is binary or exceeds 1 MiB.')
    return {'path':relative,'content':raw.decode('utf-8')}


def save_file(store, relative, content, create=False):
    p = workspace_path(store, relative, new=create)
    if p.suffix.lower() not in nexctl.TEXT or len(content.encode()) > nexctl.MAX_FILE: raise ValueError('Use a supported text extension and at most 1 MiB.')
    if p.exists() and (not p.is_file() or create): raise ValueError('File already exists or is not regular.')
    # Write atomically; refuse overwrite on create. Preserve original mode on edit.
    import tempfile
    fd, temp = tempfile.mkstemp(prefix='.edit-', dir=p.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            if not create: os.fchmod(f.fileno(), stat.S_IMODE(p.stat().st_mode))
            f.write(content); f.flush(); os.fsync(f.fileno())
        if create: os.link(temp, p)
        else: os.replace(temp, p)
        dfd = os.open(p.parent, os.O_DIRECTORY)
        try: os.fsync(dfd)
        finally: os.close(dfd)
    finally:
        if os.path.exists(temp): os.unlink(temp)
    store.log('workspace.saved', path=relative)
    return {'saved':relative, 'index_stale':True}


def events(store):
    if not store.events.exists(): return []
    fd = os.open(store.events, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode): return []
        f.seek(max(0, os.fstat(f.fileno()).st_size - 128 * 1024))
        raw = f.read(128 * 1024).splitlines()
    output = []
    for line in raw[-100:]:
        try: output.append(json.loads(line))
        except (ValueError, UnicodeError): pass
    return output[::-1]


class Metrics:
    def __init__(self):
        self.lock = threading.Lock(); self.previous = None; self.history = []
    def get(self):
        with self.lock:
            h = nexctl.health()
            vals = [int(v) for v in Path('/proc/stat').read_text().splitlines()[0].split()[1:9]]
            total, idle = sum(vals), vals[3] + vals[4]
            rx = tx = 0
            for line in Path('/proc/net/dev').read_text().splitlines()[2:]:
                interface, values = line.split(':',1)
                if interface.strip() == 'lo': continue
                parts = values.split(); rx += int(parts[0]); tx += int(parts[8])
            stamp = time.monotonic(); cpu = down = up = None
            if self.previous:
                ts, pt, pi, pr, px = self.previous
                if total > pt: cpu = round(100 * max(0, min(1, 1-(idle-pi)/(total-pt))),1)
                if stamp > ts:
                    down = round(max(0,rx-pr)*8/(stamp-ts)/1e6,3); up = round(max(0,tx-px)*8/(stamp-ts)/1e6,3)
            self.previous = stamp,total,idle,rx,tx
            temps = []
            for p in Path('/sys/class/thermal').glob('thermal_zone*/temp'):
                try:
                    val = float(p.read_text())/1000
                    if -20 <= val <= 150: temps.append(val)
                except (OSError,ValueError): pass
            h.update(cpu_pct=cpu, memory_used_pct=round(100-h['memory_available_pct'],1), disk_used_pct=round(100-h['root_free_pct'],1), network_down_mbps=down, network_up_mbps=up, temperature_c=max(temps) if temps else None)
            self.history.append({k:h[k] for k in ('at','cpu_pct','memory_used_pct','disk_used_pct')}); self.history = self.history[-60:]
            h['history'] = list(self.history)
            return h


class API:
    def __init__(self, store): self.store=store; self.metrics=Metrics(); self.ai_lock=threading.Lock()
    def get(self, route, query):
        s=self.store
        if route=='health':
            h=self.metrics.get()
            with s.lock():
                ps.sample(s,h)
                h['forecast']=ps.forecast(s)
            return h
        with s.lock():
            if route=='preferences': return ps.preferences(s)
            if route=='platform': return {'apps':ps.apps(),'power':ps.power(),'workflows':ps.workflows(s),'preferences':ps.preferences(s),'vault_exists':(s.home/'vault.enc').is_file(),'container_installed':bool(shutil.which('podman'))}
            if route=='info': return {'version':nexctl.VERSION,'workspace':str(s.workspace),'index_exists':s.index.exists(),'sandbox_available':bool(shutil.which('bwrap')),'ai_endpoint':'127.0.0.1:11434','security_scope':'Local control center; not system-wide monitoring.'}
            if route=='files': return list_workspace(s)
            if route=='file': return read_file(s, query.get('path',[''])[0])
            if route=='search': return s.search(query.get('q',[''])[0][:500])
            if route=='snapshots': return s.list_snapshots()
            if route=='events': return events(s)
            if route=='tasks': return nexctl.read_json(s.home/'tasks.json', [])
            if route=='security':
                return {'store_private':not bool(s.home.stat().st_mode & 0o077),'sandbox_installed':bool(shutil.which('bwrap')),'sandbox_verified':False,'ai_loopback_only':True,'shell_execution':False,'scope':'NexOS events only; no system-wide firewall or access audit.'}
        raise KeyError(route)
    def post(self, route, data):
        s=self.store
        if route=='semantic':
            if not self.ai_lock.acquire(blocking=False): raise ValueError('Another local AI request is running.')
            try: return ps.semantic_search(s,text_field(data,'query',500),text_field(data,'model',150),data.get('confirm'))
            finally: self.ai_lock.release()
        if route=='ask':
            if not self.ai_lock.acquire(blocking=False): raise ValueError('Another AI request is running.')
            try: return nexctl.local_ask(text_field(data,'model',150),text_field(data,'prompt',16000),data.get('include_health') is True)
            finally: self.ai_lock.release()
        with s.lock():
            if route=='preferences': return ps.set_preferences(s,data)
            if route=='launch': return ps.launch(s,text_field(data,'app',60),data.get('confirm'))
            if route=='workflow-save': return ps.save_workflow(s,text_field(data,'name',64),data.get('steps'))
            if route=='workflow-run': return ps.run_workflow(s,text_field(data,'name',64),data.get('steps'),data.get('confirm'))
            if route=='project-create': return ps.create_project(s,text_field(data,'name',64),text_field(data,'template',20),text_field(data,'image',350))
            if route=='index': return s.rebuild_index()
            if route=='recover': return s.recover()
            if route=='snapshot': return s.snapshot(text_field(data,'name',64))
            if route=='restore':
                if data.get('confirm') is not True: raise ValueError('Explicit confirmation required.')
                return s.restore(text_field(data,'name',64))
            if route=='save': return save_file(s,text_field(data,'path',512),text_field(data,'content',nexctl.MAX_FILE),data.get('create') is True)
            if route=='mkdir':
                relative=text_field(data,'path',512); p=workspace_path(s,relative,new=True); p.mkdir(mode=0o700); s.log('workspace.directory',path=relative); return {'created':relative}
            if route=='tasks':
                tasks=data.get('tasks')
                if not isinstance(tasks,list) or len(tasks)>100 or any(not isinstance(t,dict) or not isinstance(t.get('text'),str) or not 1<=len(t['text'])<=200 or type(t.get('done')) is not bool for t in tasks): raise ValueError('Invalid task list.')
                tasks=[{'text':t['text'],'done':t['done']} for t in tasks]; nexctl.atomic_json(s.home/'tasks.json',tasks); return tasks
            if route=='plan':
                op=text_field(data,'operation',30)
                plans={'index':'Rebuild the private workspace full-text index.','recover':'Check index integrity and quarantine/rebuild if needed.','snapshot':'Copy the quiescent workspace into a named recovery point.','status':'Read local system telemetry without modifications.'}
                if op not in plans: raise ValueError('Unsupported operation.')
                return {'operation':op,'description':plans[op],'executed':False,'requires_confirmation':op!='status'}
        raise KeyError(route)


class Server(http.server.ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self, addr, api, token):
        super().__init__(addr, Handler); self.api=api; self.token=token

class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_): pass
    def setup(self):
        super().setup(); self.connection.settimeout(15)
    def reply(self,status,body,content_type='application/json'):
        if content_type=='application/json': body=json.dumps(body,ensure_ascii=False).encode()
        self.send_response(status); self.send_header('Content-Type',content_type); self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Referrer-Policy','no-referrer'); self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers(); self.wfile.write(body)
    def guard(self,api=False):
        host=f'127.0.0.1:{self.server.server_port}'
        if self.headers.get('Host')!=host or self.headers.get('Origin',f'http://{host}')!=f'http://{host}': raise PermissionError('Origin rejected.')
        if api and not hmac.compare_digest(self.headers.get('X-NexOS-Token',''),self.server.token): raise PermissionError('Invalid session. Relaunch NexOS.')
    def handle_route(self,post=False):
        try:
            parsed=urllib.parse.urlsplit(self.path); route=parsed.path
            self.guard(route.startswith('/api/'))
            if route.startswith('/api/'):
                name=route.removeprefix('/api/')
                if post:
                    if self.headers.get_content_type()!='application/json': raise ValueError('JSON required.')
                    size=int(self.headers.get('Content-Length','0'))
                    if not 0<size<=MAX_BODY: raise ValueError('Invalid request length.')
                    data=json.loads(self.rfile.read(size));
                    if not isinstance(data,dict): raise ValueError('JSON object required.')
                    result=self.server.api.post(name,data)
                else: result=self.server.api.get(name,urllib.parse.parse_qs(parsed.query))
                return self.reply(200,result)
            if post: raise KeyError(route)
            assets={'/':'index.html','/app.js':'app.js','/style.css':'style.css','/wallpaper.svg':'wallpaper.svg'}
            filename=assets[route]; content=(WEB/filename).read_bytes(); self.reply(200,content,mimetypes.guess_type(filename)[0] or 'application/octet-stream')
        except PermissionError as e: self.reply(403,{'error':str(e)})
        except KeyError: self.reply(404,{'error':'Unknown route'})
        except (OSError,ValueError,RuntimeError,sqlite3.Error) as e: self.reply(400,{'error':str(e)})
    def do_GET(self): self.handle_route()
    def do_POST(self): self.handle_route(True)


def main():
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('--port',type=int,default=0); parser.add_argument('--no-browser',action='store_true'); parser.add_argument('--app-window',action='store_true',help='Launch Chromium in app mode if installed'); parser.add_argument('--native',action='store_true',help='Launch GTK/WebKit control center'); args=parser.parse_args()
    if os.geteuid()==0: parser.error('Run NexOS desktop as a normal user, never root.')
    if not Path('/proc/meminfo').exists(): parser.error('Linux is required; use a Linux VM on macOS/Windows.')
    server=Server(('127.0.0.1',args.port),API(nexctl.Store()),secrets.token_urlsafe(32))
    url=f'http://127.0.0.1:{server.server_port}/#session={server.token}'
    print('NexOS local desktop (private session): '+url,flush=True)
    if args.native and not args.no_browser:
        child=subprocess.Popen([os.sys.executable,str(Path(__file__).with_name('native_shell.py'))],stdin=subprocess.PIPE,text=True)
        try: child.stdin.write(url+'\n'); child.stdin.close()
        except BrokenPipeError:
            child.wait(); server.server_close(); raise SystemExit('Native window could not start. Use the browser launcher.')
        def wait_window():
            child.wait(); server.shutdown()
        threading.Thread(target=wait_window,daemon=True).start()
    elif not args.no_browser:
        chromium=shutil.which('chromium') if args.app_window else None
        if chromium: subprocess.Popen([chromium, '--app='+url],start_new_session=True)
        else: webbrowser.open(url)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()

if __name__=='__main__': main()
