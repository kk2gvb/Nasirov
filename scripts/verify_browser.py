"""Real HTTP + browser + SQLite evidence on an isolated database. No user DB is touched.
Install requirements-dev.txt and playwright; use chromium or set CHROMIUM_PATH.
"""
import argparse
import json
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=ROOT / 'verification')
    args = parser.parse_args()
    out = args.output.resolve(); out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / 'verify.db'
        env = dict(os.environ, NEOQC_DB=str(db), NEOQC_LOG_FILE=str(Path(tmp)/'server.log'), NEOQC_SECRET='verification-only')
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0)); port = sock.getsockname()[1]
        base = f'http://127.0.0.1:{port}'
        subprocess.run([sys.executable,'seed_demo.py'], cwd=ROOT,env=env,check=True)
        with (out/'server.log').open('w',encoding='utf-8') as log:
            server=subprocess.Popen([sys.executable,'-m','uvicorn','main:app','--host','127.0.0.1','--port',str(port)],cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
            try:
                for _ in range(100):
                    try:
                        if httpx.get(base+'/openapi.json',timeout=1).status_code==200:break
                    except httpx.HTTPError:pass
                    time.sleep(.1)
                else:raise RuntimeError('Server did not start')
                spec=httpx.get(base+'/openapi.json').json(); (out/'openapi.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2))
                docs=httpx.get(base+'/docs'); assert docs.status_code==200 and 'SwaggerUIBundle' in docs.text
                evidence=[]
                def snapshot():
                    with sqlite3.connect(db) as c:
                        c.row_factory=sqlite3.Row
                        queries={'users':'SELECT id,email,role FROM users ORDER BY id','studies':'SELECT id,sample_id,patient_id,material,platform,status FROM studies ORDER BY id','qc_results':'SELECT id,study_id,status,mean_quality,gc_percent,adapters_percent,warnings FROM qc_results ORDER BY id','jobs':'SELECT id,study_id,state FROM jobs ORDER BY id'}
                        return {k:[dict(x) for x in c.execute(v)] for k,v in queries.items()}
                with sync_playwright() as pw:
                    executable=os.getenv('CHROMIUM_PATH') or shutil.which('chromium') or shutil.which('google-chrome')
                    browser=pw.chromium.launch(executable_path=executable,headless=True,args=['--no-sandbox'])
                    ctx=browser.new_context(viewport={'width':1200,'height':980},device_scale_factor=1)
                    page=ctx.new_page(); page.goto(base); page.locator('#login').wait_for(state='visible');page.locator('#login').screenshot(path=out/'login.png')
                    def call(uc, method, path, expected, data=None):
                        before=snapshot(); kw={'method':method}
                        if data is not None:kw['data']=data
                        r=ctx.request.fetch(base+path,**kw); assert r.status==expected,(method,path,r.status,r.text())
                        try:body=r.json()
                        except Exception:body=r.text()[:120]
                        safe_data={k:('***' if k=='password' else v) for k,v in data.items()} if data else None
                        entry={'uc':uc,'method':method,'path':path,'status':r.status,'request':safe_data,'response':body,'before':before,'after':snapshot()}
                        evidence.append(entry); print(f'{uc}: {method} {path} -> {r.status}'); return body
                    def view(selector=None,filename=None):
                        page.goto(base);page.locator('#app').wait_for(state='visible');page.wait_for_function("document.getElementById('total').textContent !== '—'")
                        page.wait_for_timeout(200)
                        if selector: page.locator(selector).screenshot(path=out/filename)
                        elif filename:page.screenshot(path=out/filename,full_page=True)
                    def signin(email):return call('UC-02','POST','/users/signin',200,{'email':email,'password':'demo-password'})
                    call('UC-02','GET','/studies',401)
                    signin('admin@example.com'); view('#admin','admin_before.png')
                    u=call('UC-01','POST','/users/signup',201,{'email':'report@example.com','password':'demo-password','role':'laboratory_technician'}); uid=u['id'];assert 'password' not in u
                    call('UC-01','POST','/users/signup',409,{'email':'report@example.com','password':'demo-password','role':'laboratory_technician'})
                    call('UC-03','PUT',f'/users/{uid}/role',200,{'role':'bioinformatician'});view('#admin','admin.png')
                    assert page.locator('#userRows').get_by_text('report@example.com').count()==1
                    call('UC-02','POST','/users/signout',200);signin('lab@example.com')
                    call('UC-02','GET','/users',403)
                    s=call('UC-04','POST','/studies',201,{'sample_id':'SAMPLE-REPORT','patient_id':'PATIENT-001','material':'RNA','platform':'Illumina NovaSeq'});sid=s['id']; path=f'/studies/{sid}'
                    view('#research','created.png'); assert page.locator('#researchRows').get_by_text('SAMPLE-REPORT').count()==1;assert page.locator('#deleteStudy').is_hidden()
                    call('UC-05','GET','/studies?query=SAMPLE-REPORT',200);call('UC-05','GET',path,200)
                    page.locator('#search').fill('SAMPLE-REPORT');page.wait_for_timeout(450);assert page.locator('#researchRows').get_by_text('SAMPLE-REPORT').count()==1
                    page.locator('#search').fill('NONEXISTENT');page.wait_for_timeout(450);assert page.locator('#researchRows').get_by_text('Исследования не найдены').count()==1
                    call('UC-06','PUT',path,200,{'platform':'Illumina NextSeq'});view('#research','edited.png');assert 'NextSeq' in page.locator('#selectedInfo').inner_text()
                    call('UC-07','DELETE',path,403)
                    call('UC-08','POST',path+'/run',200);call('UC-08','POST',path+'/run',409);view('.service','running.png');assert page.locator('#jobRun').inner_text()=='1'
                    call('UC-09','GET',path+'/status',200);call('UC-12','GET','/jobs',200);call('UC-13','GET','/dashboard/summary',200)
                    call('UC-02','POST','/users/signout',200);signin('bio@example.com')
                    call('UC-11','POST',path+'/demo-complete',200);call('UC-10','GET',path+'/qc',200);call('UC-10','GET',path+'/warnings',200);call('UC-12','GET','/jobs',200);call('UC-13','GET','/dashboard/summary',200)
                    view(filename='dashboard_full.png');page.locator('#qc').screenshot(path=out/'qc.png');page.locator('#summary').screenshot(path=out/'summary.png');page.locator('.service').screenshot(path=out/'completed_jobs.png')
                    assert '35.7' in page.locator('#metricRow').inner_text();assert page.locator('#pass').inner_text()=='1'
                    with page.expect_download() as downloaded:page.locator('#exportQC').click()
                    downloaded.value.save_as(out/'result.csv');assert '35.7' in (out/'result.csv').read_text(encoding='utf-8-sig')
                    page.goto(base+'/ui/studies');assert 'SAMPLE-REPORT' in page.locator('body').inner_text();page.locator('main').screenshot(path=out/'jinja.png')
                    page.goto(base+f'/ui/studies/{sid}');assert 'PASS' in page.locator('body').inner_text();page.locator('main').screenshot(path=out/'jinja_detail.png')
                    call('UC-07','DELETE',path,200);call('UC-07','GET',path,404);view('#research','deleted.png');assert page.locator('#researchRows').get_by_text('Исследования не найдены').count()==1
                    assert not snapshot()['studies'] and not snapshot()['qc_results'] and not snapshot()['jobs']
                    browser.close()
                (out/'trace.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
                print(f'PASS: {len(evidence)} real HTTP requests, SQLite snapshots and browser assertions; Swagger HTML/OpenAPI checked (not interactive Swagger).')
            finally:
                server.terminate();server.wait(timeout=10)

if __name__=='__main__':main()
