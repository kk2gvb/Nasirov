"""KLM comparisons; never pool different interface versions or synthetic and real observations."""
import argparse
import csv
import json
import math
from pathlib import Path
from statistics import mean, stdev

BASELINES = {'lab2': {'T1':9.36,'T2':11.10,'T3':6.20,'T4':5.00},
             'lab3': {'T1':12.72,'T2':11.10,'T3':2.50,'T4':2.50}}

def observations(events, version):
    """First complete successful attempt per participant/task; require matching start."""
    starts, seen, out = {}, set(), []
    for e in sorted(events,key=lambda e: str(e.get('timestamp',''))):
        if e.get('version','lab2') != version or e.get('source','observed') != 'observed':
            continue
        p,s,t = (e.get(k) for k in ('participant_id','session_id','task_id'))
        if not all(isinstance(v,str) and v for v in (p,s,t)) or t not in BASELINES[version]:
            continue
        key=(p,s,t,e.get('attempt_id','legacy'))
        a=e.get('action')
        if a=='task_start': starts[key]=e
        elif a=='task_cancel': starts.pop(key,None)
        elif a=='task_end':
            start=starts.pop(key,None)
            if not start or e.get('outcome')!='success' or not e.get('details',{}).get('completed'):
                continue
            ms=e.get('elapsed_ms')
            if not isinstance(ms,(float,int)) or isinstance(ms,bool) or not math.isfinite(ms) or ms<=0:
                continue
            if (p,t) in seen: continue
            seen.add((p,t)); out.append({'participant_id':p,'task_id':t,'seconds':ms/1000,'source':'observed'})
    return out

def summarize(rows,version, *, illustrative=False):
    from scipy.stats import t as student
    ans=[]
    for task,ref in BASELINES[version].items():
        vals=[float(r['seconds']) for r in rows if r['task_id']==task and (illustrative or r.get('source')=='observed')]
        if any(not math.isfinite(x) or x<=0 for x in vals): raise ValueError('Некорректное время')
        n=len(vals); d={'task':task,'n':n,'goms':ref,'mean':mean(vals) if vals else None,'sd':None,'variance':None,'t':None,'critical':None,'p':None,'low':None,'high':None,'decision':'Недостаточно данных'}
        if n>=2:
            sd=stdev(vals); m=d['mean']; crit=float(student.ppf(.975,n-1)); se=sd/math.sqrt(n)
            d.update(sd=sd,variance=sd**2,critical=crit,low=m-crit*se,high=m+crit*se)
            if sd>0:
                stat=(m-ref)/se; p=float(2*student.sf(abs(stat),n-1)); d.update(t=stat,p=p,decision=('H0 отвергается' if abs(stat)>=crit else 'H0 не отвергается'))
            else: d['decision']='Нулевая дисперсия; t не определён'
            if n<10: d['decision']+='; n < 10'
        if illustrative: d['decision']='Модельный пример: '+d['decision']
        ans.append(d)
    return ans

def load_jsonl(paths):
    events=[]
    for path in paths:
        for line in Path(path).read_text(encoding='utf-8-sig').splitlines():
            if line.strip(): events.append(json.loads(line))
    return events

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('files',nargs='+');p.add_argument('--version',choices=BASELINES,default='lab3');p.add_argument('--illustrative-csv',action='store_true');p.add_argument('--output',default='usability_results.json');a=p.parse_args()
    if a.illustrative_csv:
        if len(a.files)!=1: p.error('Один CSV')
        with open(a.files[0],encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
        if any(r.get('version')!=a.version for r in rows): p.error('Версия CSV не совпадает')
    else: rows=observations(load_jsonl(a.files),a.version)
    result={'version':a.version,'illustrative':a.illustrative_csv,'observations':rows,'statistics':summarize(rows,a.version,illustrative=a.illustrative_csv)}
    Path(a.output).write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8');print(json.dumps(result['statistics'],ensure_ascii=False,indent=2))
if __name__=='__main__': main()
