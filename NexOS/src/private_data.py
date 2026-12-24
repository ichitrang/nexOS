# SPDX-License-Identifier: MIT
"""Encrypted local vault and explicit portable workspace transfers."""
import io
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import tempfile
import zipfile
import nexctl

LIMIT=64*1024*1024
VAULT_LIMIT=1024*1024


def crypto():
    try:
        from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        from cryptography.exceptions import InvalidTag
        return Scrypt,AESGCM,InvalidTag
    except ImportError as e: raise RuntimeError('Install python3-cryptography. No plaintext fallback.') from e


def key(passphrase,salt):
    if not isinstance(passphrase,str) or not 12<=len(passphrase)<=1024: raise ValueError('Passphrase must contain 12–1024 characters.')
    Scrypt,_,_=crypto()
    return Scrypt(salt=salt,length=32,n=32768,r=8,p=1).derive(passphrase.encode())


def encrypt(payload,passphrase,kind):
    if len(payload)>(VAULT_LIMIT if kind=='vault' else LIMIT): raise ValueError('Payload exceeds size limit.')
    _,AESGCM,_=crypto(); salt=os.urandom(16); nonce=os.urandom(12)
    magic=('NexOS:'+kind+':v1').encode(); cipher=AESGCM(key(passphrase,salt)).encrypt(nonce,payload,magic)
    return magic+b'\x00'+salt+nonce+cipher


def decrypt(blob,passphrase,kind):
    limit=VAULT_LIMIT if kind=='vault' else LIMIT
    magic=('NexOS:'+kind+':v1').encode(); start=len(magic)+1
    if not blob.startswith(magic+b'\x00') or not start+44<=len(blob)<=limit+start+44: raise ValueError('Invalid encrypted file header or size.')
    _,AESGCM,InvalidTag=crypto()
    try: return AESGCM(key(passphrase,blob[start:start+16])).decrypt(blob[start+16:start+28],blob[start+28:],magic)
    except InvalidTag as e: raise ValueError('Wrong passphrase or damaged encrypted file.') from e


def read_bounded(path,limit):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode): raise ValueError('Regular file required.')
        data=f.read(limit+1)
    if len(data)>limit: raise ValueError('File exceeds limit.')
    return data


def atomic_bytes(path,payload):
    fd,tmp=tempfile.mkstemp(prefix='.encrypted-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(payload); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,path)
        fd=os.open(path.parent,os.O_DIRECTORY)
        try: os.fsync(fd)
        finally: os.close(fd)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)


def load_vault(store,passphrase):
    p=store.home/'vault.enc'
    if not p.exists() and not p.is_symlink(): return {}
    values=json.loads(decrypt(read_bounded(p,VAULT_LIMIT+128),passphrase,'vault'))
    if not isinstance(values,dict) or len(values)>500 or any(not isinstance(k,str) or not isinstance(v,str) for k,v in values.items()): raise ValueError('Invalid vault data.')
    return values


def save_vault(store,passphrase,values):
    if len(values)>500: raise ValueError('Vault entry limit reached.')
    atomic_bytes(store.home/'vault.enc',encrypt(json.dumps(values,ensure_ascii=False).encode(),passphrase,'vault'))


def vault_action(store,action,passphrase,name=None,value=None):
    if action!='list': nexctl.valid_name(name)
    with store.lock():
        values=load_vault(store,passphrase)
        if action=='list': return sorted(values)
        if action=='get':
            if name not in values: raise ValueError('Unknown vault entry.')
            return values[name]
        if action=='set':
            if not isinstance(value,str) or len(value)>8192: raise ValueError('Secret exceeds 8,192 characters.')
            values[name]=value
        elif action=='delete':
            if name not in values: raise ValueError('Unknown vault entry.')
            del values[name]
        else: raise ValueError('Unknown vault action.')
        save_vault(store,passphrase,values)
        # Do not log entry names, passphrases or secrets.
        store.log('vault.updated',action=action)
        return {'updated':True}


def safe_name(name):
    if not isinstance(name,str) or not name or '\\' in name or '\x00' in name or len(name)>1024 or any(ord(c)<32 for c in name): raise ValueError('Unsafe transfer path.')
    p=PurePosixPath(name)
    if p.is_absolute() or any(c in ('','.','..') for c in name.rstrip('/').split('/')) or not p.parts or ':' in p.parts[0]: raise ValueError('Unsafe transfer path.')
    return p


def export_bundle(store,target,passphrase):
    target=Path(target).expanduser().absolute()
    if target.is_relative_to(store.home): raise ValueError('Export outside NexOS private store.')
    out=io.BytesIO(); count=total=0
    with store.lock(), zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z:
        for directory,dirs,files in os.walk(store.workspace,followlinks=False):
            for name in sorted(dirs+files):
                p=Path(directory)/name; rel=p.relative_to(store.workspace).as_posix(); safe_name(rel)
                mode=p.lstat().st_mode; count+=1
                if count>nexctl.MAX_FILES: raise ValueError('Transfer entry limit exceeded.')
                if stat.S_ISDIR(mode): z.writestr(rel+'/',b''); continue
                if not stat.S_ISREG(mode): raise ValueError('Transfers do not support links or special files.')
                data=read_bounded(p,LIMIT-total); total+=len(data)
                z.writestr(rel,data)
                if out.tell()>LIMIT: raise ValueError('Transfer exceeds 64 MiB.')
    blob=encrypt(out.getvalue(),passphrase,'workspace')
    fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,'wb') as f: f.write(blob); f.flush(); os.fsync(f.fileno())
    except BaseException:
        target.unlink(missing_ok=True); raise
    with store.lock(): store.log('transfer.exported',entries=count)
    return {'entries':count,'bytes':len(blob),'target':str(target)}


def import_bundle(store,source,name,passphrase):
    nexctl.valid_name(name)
    raw=decrypt(read_bounded(Path(source),LIMIT+128),passphrase,'workspace')
    with store.lock():
        dest=store.workspace/name
        if dest.exists() or dest.is_symlink(): raise ValueError('Import destination already exists.')
        stage=Path(tempfile.mkdtemp(prefix='.import-',dir=store.workspace))
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                items=z.infolist(); total=sum(x.file_size for x in items)
                if len(items)>nexctl.MAX_FILES or total>LIMIT: raise ValueError('Transfer expansion exceeds limits.')
                seen=set()
                for item in items:
                    p=safe_name(item.filename); normalized=p.as_posix()
                    if normalized in seen: raise ValueError('Duplicate transfer path.')
                    seen.add(normalized)
                    mode=(item.external_attr>>16)&0xffff
                    if stat.S_IFMT(mode) not in (0,stat.S_IFDIR,stat.S_IFREG): raise ValueError('Unsupported transfer entry type.')
                    file=stage.joinpath(*p.parts)
                    if item.is_dir(): file.mkdir(parents=True,exist_ok=True,mode=0o700)
                    else:
                        file.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
                        with z.open(item) as src, file.open('xb') as dst:
                            remaining=item.file_size
                            while remaining:
                                chunk=src.read(min(65536,remaining))
                                if not chunk: raise ValueError('Truncated transfer entry.')
                                dst.write(chunk); remaining-=len(chunk)
                            if src.read(1): raise ValueError('Expanded entry exceeds declared size.')
                        file.chmod(0o600)
            os.rename(stage,dest)
        finally:
            if stage.exists(): shutil.rmtree(stage)
        store.log('transfer.imported',entries=len(items),destination=name)
    return {'imported':name,'entries':len(items),'index_stale':True}
