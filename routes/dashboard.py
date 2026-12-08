from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from database.connection import get_session
from models.qc import Job, QCResult
from models.studies import Study

dashboard_router = APIRouter(tags=["Dashboard + SQLite"])


@dashboard_router.get("/summary")
async def get_dashboard_summary(session: Session = Depends(get_session)):
    studies = session.exec(select(Study)).all()
    jobs = session.exec(select(Job)).all()
    results = session.exec(select(QCResult)).all()

    return {
        "studies_total": len(studies),
        "running": sum(1 for job in jobs if job.state == "running"),
        "pass": sum(1 for result in results if result.status == "PASS"),
        "warn": sum(1 for result in results if result.status == "WARN"),
        "fail": sum(1 for result in results if result.status == "FAIL"),
    }


@dashboard_router.get("/results", response_model=list[QCResult])
async def get_results(session: Session = Depends(get_session)):
    return session.exec(select(QCResult)).all()
