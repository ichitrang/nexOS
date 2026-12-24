#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Optional Chromium integration test (requires Python Playwright + Chromium)."""
import base64, json, os, pathlib, sys, tempfile, threading, urllib.parse
from playwright.sync_api import sync_playwright, expect
ROOT=pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
import nexctl, desktop

def main():
    with tempfile.TemporaryDirectory() as tmp:
        store=nexctl.Store(pathlib.Path(tmp)/'store'); api=desktop.API(store); server=desktop.Server(('127.0.0.1',0),api,'browser-test-only'); thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
        shots=pathlib.Path(os.environ.get('NEXOS_SCREENSHOTS',str(ROOT/'screenshots'))); shots.mkdir(parents=True,exist_ok=True)
        errors=[]
        try:
            with sync_playwright() as pw:
                args=['--no-sandbox'] if os.environ.get('NEXOS_TEST_NO_BROWSER_SANDBOX')=='1' else []
                browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM','/usr/bin/chromium'),headless=True,args=args)
                page=browser.new_page(viewport={'width':1440,'height':960},device_scale_factor=1)
                page.on('pageerror',lambda e:errors.append(str(e)))
                page.on('dialog',lambda d:d.accept())
                if os.environ.get('NEXOS_BROWSER_OFFLINE')=='1':
                    # No network navigation. Test real UI JS and backend methods via a test-only
                    # bridge; HTTP transport is covered independently by test_desktop.py.
                    def bridge(path, data):
                        try:
                            parsed=urllib.parse.urlsplit(path); route=parsed.path.removeprefix('/api/')
                            result=api.get(route,urllib.parse.parse_qs(parsed.query)) if data is None else api.post(route,json.loads(data))
                            return {'ok':True,'status':200,'body':result}
                        except Exception as exc: return {'ok':False,'status':400,'body':{'error':str(exc)}}
                    page.expose_function('__nexosTestBridge',bridge)
                    web=ROOT/'src'/'web'
                    wallpaper='data:image/svg+xml;base64,'+base64.b64encode((web/'wallpaper.svg').read_bytes()).decode()
                    css=(web/'style.css').read_text().replace('/wallpaper.svg',wallpaper)
                    html=(web/'index.html').read_text().replace('<link rel="stylesheet" href="/style.css">','<style>'+css+'</style>').replace('<script src="/app.js" defer></script>','')
                    page.set_content(html)
                    page.evaluate("""() => {Object.defineProperty(window,'sessionStorage',{value:{getItem:()=> 'browser-test-only'}}); window.fetch=async (url,opts={})=>{const r=await window.__nexosTestBridge(url,opts.body||null);return {ok:r.ok,status:r.status,json:async()=>r.body};};}""")
                    page.add_script_tag(content=(web/'app.js').read_text())
                else:
                    page.goto(f'http://127.0.0.1:{server.server_port}/#session=browser-test-only')
                expect(page.locator('#connection')).to_have_text('● Local session')
                expect(page.locator('#tasks')).to_contain_text('No tasks')
                page.locator('#new-task').fill('Review NexOS release'); page.locator('[data-action="task-add"]').click(); expect(page.locator('#tasks')).to_contain_text('Review NexOS release'); page.locator('[data-task="0"]').check(); expect(page.locator('[data-task="0"]')).to_be_checked()
                page.locator('header [data-view="files"]').click(); expect(page.locator('#file-list')).to_contain_text('empty')
                page.locator('#path').fill('NexOS-project'); page.locator('[data-action="mkdir"]').click(); expect(page.locator('#file-list')).to_contain_text('NexOS-project')
                page.locator('#path').fill('NexOS-project/README.md'); page.locator('[data-action="new-file"]').click(); expect(page.locator('#editor')).to_be_enabled(); page.locator('#editor').fill('# NexOS workspace\n\nPrivate authentication workflow.\nLocal-first development and safe recovery.'); page.locator('[data-action="save"]').click(); expect(page.locator('#toast')).to_contain_text('Saved.')
                page.locator('[data-action="index"]').click(); expect(page.locator('#toast')).to_contain_text('indexed')
                page.locator('#search').fill('authentication'); page.locator('[data-action="search"]').click(); expect(page.locator('#file-list')).to_contain_text('[authentication]')
                page.locator('#snapshot-name').fill('stable'); page.locator('[data-action="snapshot"]').click(); expect(page.locator('#snapshots')).to_contain_text('stable')
                page.locator('#editor').fill('temporary change'); page.locator('[data-action="save"]').click(); expect(page.locator('#toast')).to_contain_text('Saved.')
                page.locator('[data-action="restore"][data-name="stable"]').click(); expect(page.locator('#snapshots')).to_contain_text('before-restore-'); expect(page.locator('#editor')).to_be_disabled(); page.locator('[data-action="open"][data-path="NexOS-project/README.md"]').click(); expect(page.locator('#editor')).to_have_value('# NexOS workspace\n\nPrivate authentication workflow.\nLocal-first development and safe recovery.')
                page.locator('#path').fill('NexOS-project/app.py'); page.locator('[data-action="new-file"]').click(); expect(page.locator('#editor-title')).to_have_text('NexOS-project/app.py'); page.locator('#editor').fill('def main():\n    print("Hello, NexOS!")\n\nif __name__ == "__main__":\n    main()\n'); page.locator('[data-action="save"]').click(); expect(page.locator('#toast')).to_contain_text('Saved.')
                page.locator('[data-action="index"]').click(); expect(page.locator('#toast')).to_contain_text('indexed')
                page.locator('header [data-view="ai"]').click(); page.locator('[data-action="plan"]').click(); expect(page.locator('#plan-result')).to_contain_text('executed');
                page.locator('header [data-view="dev"]').click(); expect(page.locator('#file-list')).to_contain_text('app.py'); page.locator('[data-action="open"][data-path="NexOS-project/app.py"]').click(); expect(page.locator('#editor')).to_have_value('def main():\n    print("Hello, NexOS!")\n\nif __name__ == "__main__":\n    main()\n'); page.locator('[data-action="dev-status"]').click(); expect(page.locator('#terminal')).to_contain_text('kernel');
                page.locator('header [data-view="security"]').click(); expect(page.locator('#events')).to_contain_text('snapshot.restored'); expect(page.locator('#security-status')).to_contain_text('Disabled');
                page.locator('header [data-view="health"]').click(); expect(page.locator('#system-details')).to_contain_text('kernel'); expect(page.locator('#metrics')).to_contain_text('CPU usage');
                # Capture the actual application, with test fixture files and live host metrics.
                for v in ['desktop','ai','files','health','security','dev']:
                    page.locator(f'header nav [data-view="{v}"]').click(); page.wait_for_timeout(500)
                    if v=='ai': page.locator('[data-action="plan"]').click(); expect(page.locator('#plan-result')).to_contain_text('executed')
                    if v in ('files','dev'):
                        page.locator('[data-action="open"][data-path="NexOS-project/app.py"]').click(); expect(page.locator('#editor-title')).to_have_text('NexOS-project/app.py')
                    if v=='dev': page.locator('[data-action="dev-status"]').click(); expect(page.locator('#terminal')).to_contain_text('kernel')
                    if v=='health': page.wait_for_timeout(3200)
                    page.screenshot(path=str(shots/(v+'.png')),full_page=True)
                assert not errors, errors
                browser.close()
                print('Transport: '+('offline test bridge (no browser HTTP)' if os.environ.get('NEXOS_BROWSER_OFFLINE')=='1' else 'live HTTP')); print('PASS: six screen navigation, task create/complete, file create/edit, index/search, snapshot/restore, AI plan, dev controls, live health, security log; screenshots saved.')
        finally: server.shutdown(); server.server_close(); thread.join()
if __name__=='__main__': main()
