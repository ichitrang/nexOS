# SPDX-License-Identifier: MIT
"""NexOS local policy and platform services. No remote execution or root API."""
import contextlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import sqlite3
import stat
import subprocess
import tempfile
import time
import urllib.request
import uuid
import nexctl

PROFILES = {'balanced': 0, 'focus': 0, 'battery': 10, 'background': 5}
DEFAULT_PREFS = {'profile': 'balanced', 'theme': 'dark', 'text_size': 'normal', 'reduced_motion': False}
APPS = {'terminal': ('Terminal', '/usr/bin/xfce4-terminal', ()),
        'file-manager': ('File Manager', '/usr/bin/thunar', ()),
        'settings': ('Desktop Settings', '/usr/bin/xfce4-settings-manager', ()),
        'editor': ('Text Editor', '/usr/bin/mousepad', ()),
        'browser': ('Browser', '/usr/bin/chromium', ()),
        'office': ('LibreOffice', '/usr/bin/libreoffice', ()),
        'calculator': ('Calculator', '/usr/bin/galculator', ())}
OPERATIONS = ('status', 'index', 'recover', 'snapshot')
IMAGE = re.compile(r'[a-z0-9][a-z0-9._:/-]{0,220}@sha256:[a-f0-9]{64}\Z')
PROJECTS = {'python': ('main.py', 'print("Hello from NexOS")\n', ['python3', 'main.py']),
            'java': ('Main.java', 'class Main { public static void main(String[] args) { System.out.println("Hello from NexOS"); } }\n', ['java', 'Main.java']),
            'node': ('main.js', 'console.log("Hello from NexOS");\n', ['node', 'main.js'])}


def preferences(store):
    data = nexctl.read_json(store.home / 'preferences.json', DEFAULT_PREFS)
    return validate_preferences(data)


def validate_preferences(data):
    if not isinstance(data, dict) or set(data) != set(DEFAULT_PREFS): raise ValueError('Invalid preference fields.')
    if any(not isinstance(data[k],str) for k in ('profile','theme','text_size')) or data['profile'] not in PROFILES or data['theme'] not in ('dark', 'light', 'contrast') or data['text_size'] not in ('normal', 'large') or type(data['reduced_motion']) is not bool: raise ValueError('Unsupported preference.')
    return data


def set_preferences(store, data):
    data = validate_preferences(data)
    nexctl.atomic_json(store.home / 'preferences.json', data)
    store.log('preferences.changed', profile=data['profile'], theme=data['theme'])
    return data


def apps():
    return [{'id': k, 'name': v[0], 'installed': os.access(v[1], os.X_OK), 'isolation': 'ordinary desktop application'} for k,v in APPS.items()]


def launch(store, app, confirm):
    if confirm is not True: raise ValueError('Explicit launch confirmation required.')
    if app not in APPS: raise ValueError('Unknown application.')
    label, exe, args = APPS[app]
    if not os.access(exe, os.X_OK): raise ValueError(f'{label} is not installed.')
    if not (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')): raise ValueError('A graphical session is required.')
    profile = preferences(store)['profile']
    nice = PROFILES[profile]
    cmd = ['/usr/bin/nice', '-n', str(nice), '--', exe, *args] if nice else [exe, *args]
    # Explicit app launches only, no arbitrary command/arguments via API.
    process = subprocess.Popen(cmd, start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=store.workspace)
    store.log('app.launched', app=app, profile=profile)
    return {'requested': app, 'pid': process.pid, 'profile': profile, 'note': 'Process requested; not a sandbox or global scheduling policy.'}


def sample(store, health=None, timestamp=None):
    h = health or nexctl.health()
    timestamp = int(time.time() if timestamp is None else timestamp)
    minute = timestamp // 60
    with contextlib.closing(sqlite3.connect(store.home / 'telemetry.sqlite3', timeout=5)) as db:
        db.execute('CREATE TABLE IF NOT EXISTS samples(minute INTEGER PRIMARY KEY, disk REAL NOT NULL, memory REAL NOT NULL, load REAL NOT NULL)')
        db.execute('INSERT OR IGNORE INTO samples VALUES(?,?,?,?)', (minute, 100-h['root_free_pct'], 100-h['memory_available_pct'], h['load_1m']))
        db.execute('DELETE FROM samples WHERE minute < ?', (minute - 30*1440,))
        db.commit()
    return h


def forecast(store):
    path = store.home / 'telemetry.sqlite3'
    if not path.exists(): return {'samples': 0, 'status': 'insufficient_history', 'scope': 'root filesystem usage'}
    with contextlib.closing(sqlite3.connect(path.as_uri()+'?mode=ro', uri=True)) as db:
        rows = db.execute('SELECT minute,disk,memory,load FROM samples ORDER BY minute DESC LIMIT 43201').fetchall()[::-1]
    out = {'samples': len(rows), 'scope': 'root filesystem usage', 'status': 'insufficient_history', 'method': 'Linear trend of measured hourly buckets; estimate, not a hardware failure prediction.'}
    if len(rows) < 6 or rows[-1][0]-rows[0][0] < 1440: return out
    buckets = {}
    for minute, disk, *_ in rows: buckets.setdefault(minute//60, []).append(disk)
    points = [(hour, sum(v)/len(v)) for hour,v in sorted(buckets.items())]
    if len(points)<6: return out
    x = [(p[0]-points[0][0])/24 for p in points]; y = [p[1] for p in points]
    mx=sum(x)/len(x); my=sum(y)/len(y); den=sum((a-mx)**2 for a in x)
    slope=sum((a-mx)*(b-my) for a,b in zip(x,y))/den
    residual=sum((b-(my+slope*(a-mx)))**2 for a,b in zip(x,y)); variance=sum((b-my)**2 for b in y)
    r2=max(0,1-residual/variance) if variance else 0
    last=rows[-1][1]
    out.update(status='trend_available', disk_used_pct=round(last,2), change_pct_points_per_day=round(slope,3), fit_r2=round(r2,3), span_days=round(x[-1],2), days_to_90_pct=None)
    if last>=90: out['days_to_90_pct']=0
    elif slope>=0.1 and r2>=0.5:
        days=(90-last)/slope
        if days<=90: out['days_to_90_pct']=round(days,1)
    return out


def read_sensor(path):
    try: return path.read_text().strip()[:200]
    except OSError: return None


def power():
    devices=[]
    for p in sorted(Path('/sys/class/power_supply').glob('*'))[:20]:
        typ=read_sensor(p/'type')
        if typ: devices.append({'name':p.name,'type':typ,'status':read_sensor(p/'status'),'capacity_pct':read_sensor(p/'capacity'),'online':read_sensor(p/'online')})
    governors=sorted({v for p in Path('/sys/devices/system/cpu').glob('cpu[0-9]*/cpufreq/scaling_governor') if (v:=read_sensor(p))})
    return {'devices':devices,'governors':governors,'policy':'Read-only hardware status. App profiles lower niceness priority for new launches only.'}


def workflows(store):
    return nexctl.read_json(store.home/'workflows.json', {})


def save_workflow(store, name, steps):
    nexctl.valid_name(name)
    if not isinstance(steps,list) or not 1<=len(steps)<=8 or any(not isinstance(x,str) or x not in OPERATIONS for x in steps): raise ValueError('Select 1–8 allowlisted operations.')
    data=workflows(store)
    if name not in data and len(data)>=50: raise ValueError('Workflow limit reached.')
    data[name]=steps
    nexctl.atomic_json(store.home/'workflows.json',data)
    store.log('workflow.saved', name=name, steps=steps)
    return {'name':name,'steps':steps}


def run_workflow(store, name, expected_steps, confirm):
    if confirm is not True: raise ValueError('Explicit workflow confirmation required.')
    nexctl.valid_name(name)
    steps=workflows(store).get(name)
    if not isinstance(steps,list) or not steps or steps!=expected_steps: raise ValueError('Workflow changed or does not exist. Review the current steps.')
    if not 1<=len(steps)<=8 or any(step not in OPERATIONS for step in steps): raise ValueError('Invalid stored workflow.')
    ident=uuid.uuid4().hex[:12]; result=[]
    store.log('workflow.started', name=name, run=ident)
    for i,step in enumerate(steps):
        try:
            if step=='status': data=nexctl.health()
            elif step=='index': data=store.rebuild_index()
            elif step=='recover': data=store.recover()
            else: data=store.snapshot(f'workflow-{ident}-{i}')
            result.append({'step':step,'status':'ok','result':data})
        except (OSError,ValueError,RuntimeError,sqlite3.Error) as exc:
            result.append({'step':step,'status':'failed','error':str(exc)}); break
    ok=len(result)==len(steps) and all(x['status']=='ok' for x in result)
    store.log('workflow.finished', name=name, run=ident, success=ok)
    return {'run':ident,'name':name,'success':ok,'steps':result,'note':'Stops on first error; prior steps are retained.'}


def create_project(store,name,template,image):
    nexctl.valid_name(name)
    if not isinstance(template,str) or template not in PROJECTS or not isinstance(image,str) or not IMAGE.fullmatch(image) or '/' not in image.split('@')[0]: raise ValueError('Select a template and a fully qualified image pinned with @sha256:<64 hex>.')
    if '.' not in image.split('/')[0] and ':' not in image.split('/')[0] and image.split('/')[0]!='localhost': raise ValueError('Image must use an explicit registry.')
    dest=store.workspace/name
    if dest.exists() or dest.is_symlink(): raise ValueError('Project already exists.')
    filename, content, argv=PROJECTS[template]
    stage=Path(tempfile.mkdtemp(prefix='.project-',dir=store.workspace))
    try:
        (stage/filename).write_text(content,encoding='utf-8')
        manifest={'schema':1,'template':template,'image':image,'command':argv}
        nexctl.atomic_json(stage/'nexos-project.json',manifest)
        (stage/'README.md').write_text(f'# {name}\n\nPinned OCI image: `{image}`.\n\nReview and fetch the image manually. Run `nexops project run {name} --yes` from the NexOS user account. Execution is offline, rootless, bounded and mounts the project read-only.\n',encoding='utf-8')
        os.rename(stage,dest)
    finally:
        if stage.exists(): shutil.rmtree(stage)
    store.log('project.created',name=name,template=template)
    return {'project':name,'manifest':manifest}


def project_manifest(store,name):
    nexctl.valid_name(name); root=store.workspace/name; path=root/'nexos-project.json'
    if root.is_symlink() or not root.is_dir() or path.is_symlink() or not path.is_file() or path.stat().st_size>8192: raise ValueError('Invalid project manifest.')
    data=nexctl.read_json(path)
    if not isinstance(data,dict) or data.get('schema')!=1 or data.get('template') not in PROJECTS or not isinstance(data.get('image'),str) or not IMAGE.fullmatch(data['image']) or data.get('command')!=PROJECTS[data['template']][2]: raise ValueError('Invalid or modified project manifest.')
    if ',' in str(root) or ':' in str(root): raise ValueError('Project path incompatible with container mount.')
    return root,data


def run_project(store,name,confirm):
    if confirm is not True or os.geteuid()==0: raise ValueError('Explicit --yes and a non-root account are required.')
    root,data=project_manifest(store,name)
    podman=shutil.which('podman')
    if not podman: raise RuntimeError('Install rootless Podman first. No command was run.')
    # No network, pull, devices, privileged flags, writable host mount or user-supplied command.
    cmd=[podman,'run','--rm','--pull=never','--network=none','--read-only','--cap-drop=ALL','--security-opt=no-new-privileges','--userns=keep-id','--pids-limit=128','--memory=512m','--cpus=1','--tmpfs','/tmp:rw,nosuid,nodev,size=64m','--mount',f'type=bind,src={root},target=/workspace,ro','--workdir','/workspace',data['image'],*data['command']]
    store.log('project.run_requested',name=name)
    return subprocess.run(cmd,check=False).returncode


def local_embed(model, texts):
    if not isinstance(model,str) or not 1<=len(model)<=150: raise ValueError('Specify an installed local embedding model.')
    req=urllib.request.Request('http://127.0.0.1:11434/api/embed',data=json.dumps({'model':model,'input':texts,'truncate':True}).encode(),headers={'Content-Type':'application/json'},method='POST')
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs): raise RuntimeError('Local model redirect blocked.')
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    with opener.open(req,timeout=120) as res: raw=res.read(8*1024*1024+1)
    if len(raw)>8*1024*1024: raise ValueError('Embedding response exceeds limit.')
    rows=json.loads(raw).get('embeddings')
    if not isinstance(rows,list) or len(rows)!=len(texts): raise ValueError('Unexpected embedding response.')
    dim=len(rows[0]) if isinstance(rows[0],list) else 0
    if not 1<=dim<=4096: raise ValueError('Invalid embedding dimension.')
    for r in rows:
        if not isinstance(r,list) or len(r)!=dim or any(type(v) not in (int,float) or not math.isfinite(v) or abs(v)>1000000 for v in r): raise ValueError('Invalid embedding vector.')
    return rows


def semantic_search(store,query,model,confirm):
    if confirm is not True: raise ValueError('Authorize sending bounded workspace excerpts to your local model.')
    if not isinstance(query,str) or not 1<=len(query.strip())<=500: raise ValueError('Search query required (max 500 characters).')
    docs=[]; total=0; truncated=False
    with store.lock():
        for p in nexctl.walk_files(store.workspace):
            fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
            with os.fdopen(fd,'rb') as f:
                if not stat.S_ISREG(os.fstat(f.fileno()).st_mode): continue
                raw=f.read(8192)
            if b'\x00' in raw: continue
            text=raw.decode('utf-8',errors='ignore').strip()
            if not text: continue
            if len(docs)>=48 or total+len(raw)>196608: truncated=True; break
            docs.append((p.relative_to(store.workspace).as_posix(),text)); total+=len(raw)
    if not docs: return {'results':[],'indexed_files':0,'truncated':False,'scope':'First 8 KiB of supported visible text files'}
    vectors=local_embed(model,[query]+[x[1] for x in docs]); q=vectors[0]
    def score(v):
        den=math.sqrt(sum(x*x for x in q))*math.sqrt(sum(x*x for x in v))
        return sum(a*b for a,b in zip(q,v))/den if den else 0
    ranked=sorted([{'path':p,'score':round(score(v),5),'excerpt':t[:280]} for (p,t),v in zip(docs,vectors[1:])],key=lambda a:a['score'],reverse=True)[:20]
    with store.lock(): store.log('semantic.search', files=len(docs),model=model)
    return {'results':ranked,'indexed_files':len(docs),'truncated':truncated,'scope':'First 8 KiB of supported visible text files; on-demand, no persistent embeddings.'}
