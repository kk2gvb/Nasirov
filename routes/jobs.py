from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from database.connection import get_session
from models.qc import Job

jobs_router = APIRouter(tags=["Jobs + SQLite"])


@jobs_router.get("")
async def get_jobs(session: Session = Depends(get_session)):
    jobs = session.exec(select(Job)).all()
    return {
        "jobs": jobs,
        "summary": {
            "running": sum(1 for job in jobs if job.state == "running"),
            "queued": sum(1 for job in jobs if job.state == "queued"),
            "completed": sum(1 for job in jobs if job.state == "completed"),
            "error": sum(1 for job in jobs if job.state == "error"),
        },
    }
