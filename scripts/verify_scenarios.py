"""Verify all 13 use cases using real HTTP and SQLite, on a fresh isolated database."""
import argparse
import json
import os
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path
import httpx
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=ROOT/'verification');args=p.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        db=Path(tmp)/'verify.db'; env=dict(os.environ,NEOQC_DB=str(db),NEOQC_LOG_FILE=str(Path(tmp)/'app.log'),NEOQC_SECRET='verification-only')
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        base=f'http://127.0.0.1:{port}';subprocess.run([sys.executable,'seed_demo.py'],cwd=ROOT,env=env,check=True)
        with (out/'server.log').open('w',encoding='utf-8') as log:
            server=subprocess.Popen([sys.executable,'-m','uvicorn','main:app','--host','127.0.0.1','--port',str(port)],cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
            try:
                for _ in range(100):
                    try:
                        if httpx.get(base+'/openapi.json',timeout=1).status_code==200:break
                    except httpx.HTTPError:pass
                    time.sleep(.1)
                else:raise RuntimeError('Server did not start')
                evidence=[]
                def snapshot():
                    with sqlite3.connect(db) as c:
                        c.row_factory=sqlite3.Row
                        queries={'users':'SELECT id,email,role FROM users ORDER BY id','studies':'SELECT id,sample_id,patient_id,material,platform,status FROM studies ORDER BY id','qc_results':'SELECT id,study_id,status,mean_quality,gc_percent,adapters_percent,warnings FROM qc_results ORDER BY id','jobs':'SELECT id,study_id,state FROM jobs ORDER BY id'}
                        return {k:[dict(x) for x in c.execute(v)] for k,v in queries.items()}
                with httpx.Client(base_url=base) as client:
                    spec=client.get('/openapi.json');assert spec.status_code==200;(out/'openapi.json').write_text(json.dumps(spec.json(),ensure_ascii=False,indent=2),encoding='utf-8')
                    docs=client.get('/docs');assert docs.status_code==200 and 'SwaggerUIBundle' in docs.text
                    home=client.get('/');assert home.status_code==200 and 'NeoQC — итоговый проект' in home.text and 'id="loginForm"' in home.text
                    def call(uc,method,path,expected,data=None):
                        before=snapshot();r=client.request(method,path,**({'json':data} if data is not None else {}));assert r.status_code==expected,(method,path,r.status_code,r.text)
                        body=r.json();safe={k:('***' if k=='password' else v) for k,v in data.items()} if data else None
                        evidence.append(dict(uc=uc,method=method,path=path,status=r.status_code,request=safe,response=body,before=before,after=snapshot()));print(f'{uc}: {method} {path} -> {r.status_code}');return body
                    def signin(email):return call('UC-02','POST','/users/signin',200,{'email':email,'password':'demo-password'})
                    call('UC-02','GET','/studies',401);signin('admin@example.com');u=call('UC-01','POST','/users/signup',201,{'email':'report@example.com','password':'demo-password','role':'laboratory_technician'});uid=u['id'];assert 'password' not in u
                    call('UC-01','POST','/users/signup',409,{'email':'report@example.com','password':'demo-password','role':'laboratory_technician'});call('UC-03','PUT',f'/users/{uid}/role',200,{'role':'bioinformatician'});assert any(x['id']==uid and x['role']=='bioinformatician' for x in call('UC-03','GET','/users',200))
                    call('UC-02','POST','/users/signout',200);signin('lab@example.com');call('UC-02','GET','/users',403)
                    s=call('UC-04','POST','/studies',201,{'sample_id':'SAMPLE-REPORT','patient_id':'PATIENT-001','material':'RNA','platform':'Illumina NovaSeq'});sid=s['id'];path=f'/studies/{sid}'
                    assert call('UC-05','GET','/studies?query=SAMPLE-REPORT',200)[0]['id']==sid;call('UC-05','GET',path,200);assert call('UC-05','GET','/studies?query=NONEXISTENT',200)==[]
                    assert call('UC-06','PUT',path,200,{'platform':'Illumina NextSeq'})['platform']=='Illumina NextSeq';call('UC-07','DELETE',path,403)
                    call('UC-08','POST',path+'/run',200);call('UC-08','POST',path+'/run',409);assert call('UC-09','GET',path+'/status',200)['qc_status']=='RUN';assert call('UC-12','GET','/jobs',200)['summary']['running']==1;assert call('UC-13','GET','/dashboard/summary',200)['running']==1
                    call('UC-02','POST','/users/signout',200);signin('bio@example.com');assert call('UC-11','POST',path+'/demo-complete',200)['status']=='PASS';assert call('UC-10','GET',path+'/qc',200)['mean_quality']==35.7;assert call('UC-10','GET',path+'/warnings',200)['warnings']==[];assert call('UC-12','GET','/jobs',200)['summary']['completed']==1;assert call('UC-13','GET','/dashboard/summary',200)['pass']==1
                    j=client.get('/ui/studies');assert j.status_code==200 and 'SAMPLE-REPORT' in j.text;(out/'jinja_list.html').write_text(j.text,encoding='utf-8');j=client.get('/ui/studies/'+str(sid));assert j.status_code==200 and 'PASS' in j.text;(out/'jinja_detail.html').write_text(j.text,encoding='utf-8')
                    call('UC-07','DELETE',path,200);call('UC-07','GET',path,404);assert not snapshot()['studies'] and not snapshot()['qc_results'] and not snapshot()['jobs'];assert 'SAMPLE-REPORT' not in client.get('/ui/studies').text
                (out/'trace.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
                print(f'PASS: {len(evidence)} HTTP requests; all 13 use cases; SQLite before/after; Jinja HTML; /docs HTML and OpenAPI. Interactive Swagger and browser UI not tested by this script.')
            finally:server.terminate();server.wait(timeout=10)
if __name__=='__main__':main()
