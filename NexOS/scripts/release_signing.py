# SPDX-License-Identifier: MIT
"""Detached Ed25519 signatures for local NexOS release manifests."""
import os
from pathlib import Path
import stat


def primitives():
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
        from cryptography.hazmat.primitives import serialization
        from cryptography.exceptions import InvalidSignature
        return Ed25519PrivateKey,Ed25519PublicKey,serialization,InvalidSignature
    except ImportError as exc: raise RuntimeError('Install python3-cryptography; no unsigned fallback when trust is configured.') from exc


def read_fixed(path,size,private=False):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as f:
        s=os.fstat(f.fileno())
        if not stat.S_ISREG(s.st_mode) or s.st_size!=size: raise ValueError('Unexpected signing key or signature format.')
        if private and (s.st_uid!=os.getuid() or s.st_mode&0o077): raise ValueError('Signing key must be owned by current user and mode 0600 or stricter.')
        data=f.read(size+1)
        if len(data)!=size: raise ValueError('Unexpected signing data length.')
    return data


def create_file(path,data,mode):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,mode)
    with os.fdopen(fd,'wb') as f: f.write(data); f.flush(); os.fsync(f.fileno())


def generate(private,public):
    private=Path(private); public=Path(public)
    if private.exists() or private.is_symlink() or public.exists() or public.is_symlink() or private.absolute()==public.absolute(): raise ValueError('Key files must be new and distinct.')
    P,_,S,_=primitives(); k=P.generate()
    create_file(private,k.private_bytes(S.Encoding.Raw,S.PrivateFormat.Raw,S.NoEncryption()),0o600)
    try: create_file(public,k.public_key().public_bytes(S.Encoding.Raw,S.PublicFormat.Raw),0o644)
    except BaseException:
        private.unlink(missing_ok=True); raise


def sign(folder,key):
    P,_,_,_=primitives()
    k=P.from_private_bytes(read_fixed(key,32,private=True))
    create_file(folder/'manifest.sig',k.sign((folder/'manifest.json').read_bytes()),0o444)


def verify(folder,public):
    _,P,_,InvalidSignature=primitives()
    k=P.from_public_bytes(read_fixed(public,32))
    try: k.verify(read_fixed(folder/'manifest.sig',64),(folder/'manifest.json').read_bytes())
    except (InvalidSignature,FileNotFoundError) as exc: raise ValueError('Required release signature is missing or invalid.') from exc


def pin(source,destination):
    _,P,_,_=primitives(); data=read_fixed(source,32); P.from_public_bytes(data)
    create_file(destination,data,0o400)
