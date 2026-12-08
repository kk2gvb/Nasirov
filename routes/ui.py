from pathlib import Path
from fastapi import APIRouter, Depends, Form, HTTPException, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import ValidationError
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select

from database.connection import get_session
from models.qc import QCResult
from models.studies import Study, StudyCreate

ui_router = APIRouter(tags=["Jinja UI + SQLite"])
templates = Jinja2Templates(directory=Path(__file__).resolve().parents[1] / "templates")


@ui_router.get("/studies", response_class=HTMLResponse)
async def studies_page(
    request: Request,
    session: Session = Depends(get_session),
):
    studies = session.exec(select(Study)).all()
    results = session.exec(select(QCResult)).all()
    qc_results = {result.study_id: result for result in results}

    return templates.TemplateResponse(
        request=request,
        name="studies.html",
        context={
            "studies": studies,
            "selected_study": None,
            "qc_results": qc_results,
        },
    )


@ui_router.post("/studies", status_code=303, response_class=RedirectResponse)
async def create_study_from_form(
    sample_id: str = Form(...),
    patient_id: str = Form(...),
    material: str = Form("RNA"),
    platform: str = Form("Illumina"),
    session: Session = Depends(get_session),
):
    try:
        data = StudyCreate(sample_id=sample_id, patient_id=patient_id,
                           material=material, platform=platform)
    except ValidationError:
        raise HTTPException(422, "Поля исследования не могут быть пустыми")
    study = Study.model_validate(data)
    session.add(study)
    session.commit()

    return RedirectResponse(
        url="/ui/studies",
        status_code=status.HTTP_303_SEE_OTHER,
    )


@ui_router.get("/studies/{study_id}", response_class=HTMLResponse)
async def study_page(
    request: Request,
    study_id: int,
    session: Session = Depends(get_session),
):
    study = session.get(Study, study_id)
    if study is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Исследование NeoQC с ID {study_id} не найдено.",
        )

    studies = session.exec(select(Study)).all()
    results = session.exec(select(QCResult)).all()
    qc_results = {result.study_id: result for result in results}

    return templates.TemplateResponse(
        request=request,
        name="studies.html",
        context={
            "studies": studies,
            "selected_study": study,
            "qc_results": qc_results,
        },
    )
