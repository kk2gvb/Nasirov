from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlmodel import Session, select

from database.connection import get_session
from models.qc import Job, QCResult
from models.studies import Study, StudyCreate, StudyRead, StudyUpdate
from security import current_user
from models.users import User

study_router = APIRouter(tags=["NeoQC studies + SQLite"])


def _get_study(study_id: int, session: Session) -> Study:
    study = session.get(Study, study_id)
    if study is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Исследование NeoQC с ID {study_id} не найдено.",
        )
    return study


@study_router.get("", response_model=list[StudyRead])
async def get_studies(
    query: str | None = Query(default=None),
    session: Session = Depends(get_session),
):
    statement = select(Study).order_by(Study.id.desc())
    studies = session.exec(statement).all()

    if query:
        q = query.lower()
        studies = [
            study for study in studies
            if q in study.sample_id.lower() or q in study.patient_id.lower() or q == str(study.id)
        ]

    return studies


@study_router.post("", status_code=status.HTTP_201_CREATED, response_model=StudyRead)
async def create_study(
    data: StudyCreate,
    session: Session = Depends(get_session),
):
    study = Study.model_validate(data)
    session.add(study)
    session.commit()
    session.refresh(study)
    return study


@study_router.get("/{study_id}", response_model=StudyRead)
async def get_study(
    study_id: int,
    session: Session = Depends(get_session),
):
    return _get_study(study_id, session)


@study_router.put("/{study_id}", response_model=StudyRead)
async def update_study(
    study_id: int,
    data: StudyUpdate,
    session: Session = Depends(get_session),
):
    study = _get_study(study_id, session)
    update_data = data.model_dump(exclude_unset=True)

    if "status" in update_data and update_data["status"] != study.status:
        if update_data["status"] not in ("created", "ready") or study.status not in ("created", "ready"):
            raise HTTPException(409, "Состояние QC изменяется через маршруты анализа")
    for key, value in update_data.items():
        setattr(study, key, value)

    for model in (Job, QCResult):
        for row in session.exec(select(model).where(model.study_id == study.id)).all():
            row.sample_id = study.sample_id
            session.add(row)
    session.add(study)
    session.commit()
    session.refresh(study)
    return study


@study_router.delete("/{study_id}")
async def delete_study(
    study_id: int,
    session: Session = Depends(get_session),
    user: User = Depends(current_user),
):
    if user.role == "laboratory_technician":
        raise HTTPException(403, "Лаборант не может удалять исследование")
    study = _get_study(study_id, session)
    sample_id = study.sample_id
    if study.status == "running":
        raise HTTPException(409, "Нельзя удалить исследование во время QC")
    for model in (Job, QCResult):
        for row in session.exec(select(model).where(model.study_id == study.id)).all():
            session.delete(row)
    session.flush()
    session.delete(study)
    session.commit()
    return {"message": f"Денис, исследование {sample_id} удалено из SQLite."}
