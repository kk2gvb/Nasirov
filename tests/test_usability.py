import math
import unittest
from pathlib import Path
from usability.statistics import observations, summarize, load_jsonl

BASE=Path(__file__).resolve().parents[1]
class UsabilityTests(unittest.TestCase):
    def test_p01_historical(self):
        events=load_jsonl([BASE/'usability/P01_lab2.jsonl'])
        rows=observations(events,'lab2')
        self.assertEqual({x['task_id']:x['seconds'] for x in rows}, {'T1':11.949,'T2':12.338,'T3':9.351,'T4':3.337})
        self.assertEqual(observations(events,'lab3'),[])
        self.assertTrue(all(x['t'] is None for x in summarize(rows,'lab2')))
    def test_student(self):
        # Independent arithmetic for 10 observations 1..10.
        rows=[{'task_id':'T1','seconds':x,'source':'synthetic'} for x in range(1,11)]
        s=summarize(rows,'lab3',illustrative=True)[0]
        self.assertAlmostEqual(s['mean'],5.5)
        self.assertAlmostEqual(s['variance'],55/6)
        self.assertAlmostEqual(s['critical'],2.2621571628540993)
        self.assertAlmostEqual(s['t'],(5.5-12.72)/math.sqrt((55/6)/10))
        self.assertEqual(summarize(rows,'lab3')[0]['n'],0)
    def test_attempts(self):
        def e(action,sec,attempt,**kwargs):
            return dict(version='lab3',source='observed',participant_id='TEST',session_id='s',task_id='T1',attempt_id=attempt,timestamp=f'2026-01-01T00:00:{sec:02}Z',action=action,**kwargs)
        events=[e('task_start',0,'a'),e('task_cancel',1,'a'),e('task_end',2,'a',outcome='success',details={'completed':True},elapsed_ms=2000),e('task_start',3,'b'),e('task_end',4,'b',outcome='success',details={'completed':True},elapsed_ms=1000),e('task_start',5,'c'),e('task_end',7,'c',outcome='success',details={'completed':True},elapsed_ms=2000)]
        self.assertEqual([x['seconds'] for x in observations(events,'lab3')],[1])
    def test_route(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from usability.route import router
        app=FastAPI();app.include_router(router)
        c=TestClient(app)
        self.assertEqual(c.post('/analyze',json=[]).status_code,200)
        self.assertEqual(c.post('/analyze',json={}).status_code,422)
        self.assertTrue(all(x['n']==0 for x in c.post('/analyze',json=[]).json()['statistics']))
