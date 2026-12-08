from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from database.connection import get_session
from models.qc import Job, QCResult
from models.studies import Study

qc_router = APIRouter(tags=["NeoQC QC + SQLite"])


def _get_study(study_id: int, session: Session) -> Study:
    study = session.get(Study, study_id)
    if study is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Исследование NeoQC с ID {study_id} не найдено.",
        )
    return study


@qc_router.post("/{study_id}/run")
async def run_qc(
    study_id: int,
    session: Session = Depends(get_session),
):
    study = _get_study(study_id, session)
    if study.status == "running":
        raise HTTPException(409, "QC уже запущен")
    study.status = "running"

    job = Job(study_id=study.id, sample_id=study.sample_id, state="running")
    result = session.exec(
        select(QCResult).where(QCResult.study_id == study.id)
    ).first()

    if result is None:
        result = QCResult(
            study_id=study.id,
            sample_id=study.sample_id,
            status="RUN",
        )
    else:
        result.status = "RUN"
        result.mean_quality = None
        result.gc_percent = None
        result.adapters_percent = None
        result.warnings = []

    session.add(study)
    session.add(job)
    session.add(result)
    session.commit()
    session.refresh(job)

    return {
        "message": f"Денис, QC-анализ исследования {study.sample_id} запущен.",
        "study_id": study.id,
        "job_id": job.id,
        "status": study.status,
    }


@qc_router.get("/{study_id}/status")
async def get_qc_status(
    study_id: int,
    session: Session = Depends(get_session),
):
    study = _get_study(study_id, session)
    result = session.exec(
        select(QCResult).where(QCResult.study_id == study.id)
    ).first()

    return {
        "study_id": study.id,
        "sample_id": study.sample_id,
        "study_status": study.status,
        "qc_status": result.status if result else "PENDING",
    }


@qc_router.get("/{study_id}/qc", response_model=QCResult)
async def get_qc_result(
    study_id: int,
    session: Session = Depends(get_session),
):
    _get_study(study_id, session)
    result = session.exec(
        select(QCResult).where(QCResult.study_id == study_id)
    ).first()

    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Для исследования ещё нет результатов QC.",
        )
    return result


@qc_router.post("/{study_id}/demo-complete", response_model=QCResult)
async def complete_demo_qc(
    study_id: int,
    session: Session = Depends(get_session),
):
    study = _get_study(study_id, session)
    if study.status != "running":
        raise HTTPException(409, "Сначала запустите QC")
    study.status = "completed"

    result = session.exec(
        select(QCResult).where(QCResult.study_id == study.id)
    ).first()
    if result is None:
        result = QCResult(study_id=study.id, sample_id=study.sample_id)

    result.status = "PASS"
    result.mean_quality = 35.7
    result.gc_percent = 48.2
    result.adapters_percent = 3.4
    result.warnings = []

    jobs = session.exec(
        select(Job).where(Job.study_id == study.id, Job.state == "running").order_by(Job.id)
    ).all()
    if not jobs:
        raise HTTPException(409, "Активная задача не найдена")
    for job in jobs:
        job.state = "completed"
        session.add(job)

    session.add(study)
    session.add(result)
    session.commit()
    session.refresh(result)
    return result


@qc_router.get("/{study_id}/warnings")
async def get_warnings(study_id: int, session: Session = Depends(get_session)):
    _get_study(study_id, session)
    result = session.exec(select(QCResult).where(QCResult.study_id == study_id)).first()
    return {"study_id": study_id, "warnings": result.warnings if result else []}
