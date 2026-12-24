#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Local release selection with optional pinned Ed25519 trust. No network update channel."""
import argparse, contextlib, fcntl, hashlib, json, os, pathlib, re, shutil, subprocess, sys, tempfile
import release_signing
P = pathlib.Path
HERE = P(__file__).resolve().parent.parent
OUT = P(os.environ.get("NEXOS_OUT", str(HERE/"out"))).resolve()
RELEASES = OUT/"releases"
STATE = OUT/"release-state.json"
TRUST = OUT/"trusted-release.pub"
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}\Z")
FILES = ("bzImage", "rootfs.ext4")
def name(value):
    if not isinstance(value,str) or not NAME.fullmatch(value): raise ValueError("Invalid release identifier.")
    return value
def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(4*1024*1024), b""): h.update(block)
    return h.hexdigest()
def save(path,data):
    fd,tmp = tempfile.mkstemp(prefix=".state-",dir=path.parent)
    try:
        with os.fdopen(fd,"w") as f:
            json.dump(data,f,indent=2); f.write("\n"); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,path)
        d = os.open(path.parent,os.O_DIRECTORY)
        try: os.fsync(d)
        finally: os.close(d)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
def state():
    return json.loads(STATE.read_text()) if STATE.exists() else {"active":None,"previous":None}
def verify(release):
    folder = RELEASES/name(release)
    if folder.is_symlink() or not folder.is_dir(): raise ValueError("Unknown release.")
    return verify_folder(folder,release)
def verify_folder(folder,release):
    if (folder/"manifest.json").is_symlink(): raise ValueError("Unsafe manifest.")
    if TRUST.exists() or TRUST.is_symlink(): release_signing.verify(folder,TRUST)
    manifest = json.loads((folder/"manifest.json").read_text())
    if manifest.get("release") != release or set(manifest.get("files",{})) != set(FILES):
        raise ValueError("Invalid release manifest.")
    for file in FILES:
        p=folder/file
        if p.is_symlink() or not p.is_file() or sha(p) != manifest["files"][file]:
            raise ValueError(f"Integrity mismatch: {file}")
    return folder
@contextlib.contextmanager
def lock():
    RELEASES.mkdir(parents=True,exist_ok=True,mode=0o700)
    fd=os.open(OUT/".release-lock",os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try: fcntl.flock(fd,fcntl.LOCK_EX); yield
    finally: os.close(fd)
def stage(release,sign_key=None):
    folder=RELEASES/name(release)
    if folder.exists(): raise ValueError("Release already exists.")
    tmp=P(tempfile.mkdtemp(prefix=".stage-",dir=RELEASES))
    try:
        for file in FILES:
            source=OUT/file
            if not source.is_file(): raise ValueError(f"Missing build artifact: {source}")
            # GNU cp preserves sparse ext4 images; do not run concurrent builds.
            subprocess.run(["cp","--sparse=always","--",str(source),str(tmp/file)],check=True)
            (tmp/file).chmod(0o400)
        save(tmp/"manifest.json",{"release":release,"files":{f:sha(tmp/f) for f in FILES}})
        if sign_key: release_signing.sign(tmp,sign_key)
        verify_folder(tmp,release)
        os.rename(tmp,folder)
    finally:
        if tmp.exists(): shutil.rmtree(tmp)
    return verify(release)
def activate(release):
    verify(release)
    old=state()
    if old["active"] != release: save(STATE,{"active":release,"previous":old["active"]})
    return state()
def main():
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest="cmd",required=True)
    for action in ("stage","activate","verify"):
        t=sub.add_parser(action); t.add_argument("release")
        if action=="stage": t.add_argument("--sign-key",type=P)
    sub.add_parser("rollback"); sub.add_parser("status")
    t=sub.add_parser("resolve"); t.add_argument("--release")
    t=sub.add_parser("keygen"); t.add_argument("private",type=P); t.add_argument("public",type=P)
    t=sub.add_parser("trust-key"); t.add_argument("public",type=P)
    a=p.parse_args()
    if a.cmd=="keygen":
        release_signing.generate(a.private,a.public); print("Signing key pair created. Protect the private key."); return
    with lock():
        if a.cmd=="trust-key":
            release_signing.pin(a.public,TRUST); result={"trusted_key":str(TRUST),"sha256":sha(TRUST)}
        elif a.cmd=="stage": result={"staged":str(stage(a.release,a.sign_key))}
        elif a.cmd=="activate": result=activate(a.release)
        elif a.cmd=="verify": result={"verified":str(verify(a.release))}
        elif a.cmd=="rollback":
            old=state()
            if not old["previous"]: raise ValueError("No previous active release.")
            result=activate(old["previous"])
        elif a.cmd=="resolve":
            release=a.release or state()["active"]
            if not release: raise ValueError("No active release; stage and activate one first.")
            print(verify(release)); return
        else: result={**state(),"signature_required":TRUST.exists()}
    print(json.dumps(result,indent=2))
if __name__=="__main__":
    try: main()
    except (ValueError, OSError, subprocess.SubprocessError, KeyError, RuntimeError) as e:
        print(f"release: {e}",file=sys.stderr); sys.exit(1)
