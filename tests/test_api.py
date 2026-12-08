"""Integration test with a disposable SQLite database. Run from project root."""
import os
import tempfile
import unittest
from pathlib import Path

_tmp = tempfile.TemporaryDirectory()
os.environ['NEOQC_DB'] = str(Path(_tmp.name) / 'test.db')
os.environ['NEOQC_SECRET'] = 'integration-test-only'
os.environ['NEOQC_LOG_FILE'] = str(Path(_tmp.name) / 'test.log')

from fastapi.testclient import TestClient
from sqlmodel import Session
from database.connection import engine
from main import app
from models.users import User
from security import hash_password


class NeoQCTest(unittest.TestCase):
    def test_workflow(self):
        with TestClient(app) as client:
            self.assertEqual(client.get('/studies').status_code, 401)
            with Session(engine) as session:
                session.add(User(email='admin@example.com', role='admin', password=hash_password('demo-password')))
                session.commit()
            self.assertEqual(client.get('/').status_code, 200)
            self.assertIn('NeoQC — итоговый проект', client.get('/').text)
            self.assertEqual(client.post('/users/signin', json={'email':'admin@example.com','password':'demo-password'}).status_code, 200)
            created = client.post('/users/signup', json={'email':'bio@example.com','role':'bioinformatician','password':'demo-password'})
            self.assertEqual(created.status_code, 201, created.text)
            self.assertNotIn('password', created.json())
            lab = client.post('/users/signup', json={'email':'lab@example.com','role':'laboratory_technician','password':'demo-password'})
            self.assertEqual(lab.status_code, 201)
            self.assertEqual(client.put(f"/users/{lab.json()['id']}/role", json={'role':'laboratory_technician'}).status_code, 200)
            self.assertEqual(client.post('/users/signup', json={'email':'bio@example.com','role':'bioinformatician','password':'demo-password'}).status_code, 409)
            self.assertEqual(client.post('/users/signout').status_code, 200)
            self.assertEqual(client.post('/users/signin', json={'email':'bio@example.com','password':'demo-password'}).status_code, 200)
            self.assertEqual(client.get('/users').status_code, 403)
            created = client.post('/studies', json={'sample_id':'SAMPLE-001','patient_id':'PATIENT-001'})
            self.assertEqual(created.status_code, 201, created.text)
            sid = created.json()['id']
            self.assertEqual(len(client.get('/studies?query=SAMPLE-001').json()),1)
            self.assertEqual(client.put(f'/studies/{sid}',json={'platform':'NextSeq'}).json()['platform'],'NextSeq')
            self.assertEqual(client.post(f'/studies/{sid}/run').status_code,200)
            self.assertEqual(client.post(f'/studies/{sid}/run').status_code,409)
            self.assertEqual(client.delete(f'/studies/{sid}').status_code,409)
            self.assertEqual(client.get(f'/studies/{sid}/status').json()['qc_status'],'RUN')
            self.assertEqual(client.post(f'/studies/{sid}/demo-complete').json()['status'],'PASS')
            self.assertEqual(client.get('/dashboard/summary').json()['pass'],1)
            self.assertEqual(client.get('/jobs').json()['summary']['completed'],1)
            self.assertIn('SAMPLE-001',client.get('/ui/studies').text)
            self.assertIn('PASS',client.get(f'/ui/studies/{sid}').text)
            self.assertEqual(client.post('/ui/studies',data={'sample_id':' ', 'patient_id':'P'}).status_code,422)
            self.assertEqual(client.post('/users/signout').status_code,200)
            self.assertEqual(client.post('/users/signin',json={'email':'lab@example.com','password':'demo-password'}).status_code,200)
            self.assertEqual(client.delete(f'/studies/{sid}').status_code,403)
        # Lifespan restarts; data remains in the same SQLite file.
        with TestClient(app) as client:
            self.assertEqual(client.post('/users/signin',json={'email':'bio@example.com','password':'demo-password'}).status_code,200)
            self.assertEqual(client.get(f'/studies/{sid}/qc').json()['mean_quality'],35.7)
            self.assertEqual(client.delete(f'/studies/{sid}').status_code,200)
            self.assertEqual(client.get(f'/studies/{sid}').status_code,404)
            self.assertEqual(client.get('/dashboard/results').json(),[])
            self.assertEqual(client.get('/jobs').json()['jobs'],[])


if __name__ == '__main__':
    unittest.main()
