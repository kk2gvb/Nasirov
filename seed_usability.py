"""Add a completed demo study for usability tasks, without replacing existing data."""
from sqlmodel import Session, select
from database.connection import create_db_and_tables, engine
from models.studies import Study
from models.qc import QCResult

if __name__=='__main__':
    create_db_and_tables()
    with Session(engine) as db:
        s=db.exec(select(Study).where(Study.sample_id=='SAMPLE-006')).first()
        if s is None:
            s=Study(sample_id='SAMPLE-006',patient_id='DEMO-LAB3',status='completed')
            db.add(s);db.flush();db.add(QCResult(study_id=s.id,sample_id=s.sample_id,status='PASS',mean_quality=35.7,gc_percent=48.2,adapters_percent=3.4));db.commit()
            print('Демонстрационное исследование создано')
        else: print('SAMPLE-006 уже существует; проверьте наличие готовых метрик. Данные не изменены.')
