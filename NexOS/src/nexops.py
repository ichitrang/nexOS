#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""NexOS platform operations: workflows, projects, encrypted data and forecasts."""
import argparse
import getpass
import json
import os
import sys
import zipfile
import sqlite3
import nexctl
import platform_services as ps
import private_data as pd


def password(confirm=False):
    value=getpass.getpass('Encryption passphrase: ')
    if confirm and value!=getpass.getpass('Confirm passphrase: '): raise ValueError('Passphrases do not match.')
    return value


def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='group',required=True)
    sub.add_parser('forecast'); sub.add_parser('power'); sub.add_parser('apps')
    t=sub.add_parser('launch'); t.add_argument('app',choices=ps.APPS); t.add_argument('--yes',action='store_true')
    t=sub.add_parser('sample')
    t=sub.add_parser('semantic'); t.add_argument('--model',required=True); t.add_argument('--yes',action='store_true'); t.add_argument('query')
    w=sub.add_parser('workflow').add_subparsers(dest='action',required=True)
    w.add_parser('list'); t=w.add_parser('save'); t.add_argument('name'); t.add_argument('steps',nargs='+',choices=ps.OPERATIONS)
    t=w.add_parser('run'); t.add_argument('name'); t.add_argument('steps',nargs='+',choices=ps.OPERATIONS); t.add_argument('--yes',action='store_true')
    w=sub.add_parser('project').add_subparsers(dest='action',required=True)
    t=w.add_parser('create'); t.add_argument('name'); t.add_argument('--template',required=True,choices=ps.PROJECTS); t.add_argument('--image',required=True)
    t=w.add_parser('run'); t.add_argument('name'); t.add_argument('--yes',action='store_true')
    w=sub.add_parser('vault').add_subparsers(dest='action',required=True); w.add_parser('list')
    for action in ('set','get','delete'):
        t=w.add_parser(action); t.add_argument('name');
        if action=='get': t.add_argument('--reveal',action='store_true')
        if action=='delete': t.add_argument('--yes',action='store_true')
    w=sub.add_parser('transfer').add_subparsers(dest='action',required=True)
    t=w.add_parser('export'); t.add_argument('file'); t.add_argument('--yes',action='store_true')
    t=w.add_parser('import'); t.add_argument('file'); t.add_argument('name')
    a=p.parse_args()
    if os.geteuid()==0: raise ValueError('Run as a normal user, not root.')
    s=nexctl.Store()
    if a.group=='vault':
        if a.action=='get' and not a.reveal: raise ValueError('Use --reveal only in a private terminal; secret will be printed.')
        if a.action=='delete' and not a.yes: raise ValueError('Use --yes to confirm deletion.')
        pw=password(a.action=='set' and not (s.home/'vault.enc').exists()); value=getpass.getpass('Secret value: ') if a.action=='set' else None
        result=pd.vault_action(s,a.action,pw,getattr(a,'name',None),value)
        if a.action=='get': print(result); return 0
    elif a.group=='transfer':
        if a.action=='export':
            if not a.yes: raise ValueError('Use --yes to authorize exporting all workspace files, including hidden files.')
            result=pd.export_bundle(s,a.file,password(True))
        else: result=pd.import_bundle(s,a.file,a.name,password())
    elif a.group=='semantic': result=ps.semantic_search(s,a.query,a.model,a.yes)
    elif a.group=='project' and a.action=='run': return ps.run_project(s,a.name,a.yes)
    else:
        with s.lock():
            if a.group=='forecast': result=ps.forecast(s)
            elif a.group=='power': result=ps.power()
            elif a.group=='apps': result=ps.apps()
            elif a.group=='launch': result=ps.launch(s,a.app,a.yes)
            elif a.group=='sample': result=ps.sample(s)
            elif a.group=='workflow':
                if a.action=='list': result=ps.workflows(s)
                elif a.action=='save': result=ps.save_workflow(s,a.name,a.steps)
                else: result=ps.run_workflow(s,a.name,a.steps,a.yes)
            elif a.group=='project': result=ps.create_project(s,a.name,a.template,a.image)
    print(json.dumps(result,indent=2,ensure_ascii=False)); return 0

if __name__=='__main__':
    try: sys.exit(main())
    except (OSError,ValueError,RuntimeError,sqlite3.Error,zipfile.BadZipFile) as exc:
        print(f'nexops: {exc}',file=sys.stderr); sys.exit(1)
