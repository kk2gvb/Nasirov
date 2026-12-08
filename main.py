from contextlib import asynccontextmanager
from pathlib import Path
import os
import secrets
from fastapi import Depends, FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from database.connection import create_db_and_tables
from logging_config import configure_logging
from security import current_user
from routes import (dashboard_router, jobs_router, qc_router, study_router, ui_router, user_router)

from usability.route import router as usability_router

BASE = Path(__file__).resolve().parent
logger = configure_logging()
templates = Jinja2Templates(directory=BASE / "templates")

@asynccontextmanager
async def lifespan(app):
    create_db_and_tables()
    logger.info("NeoQC: SQLite готова")
    yield

app = FastAPI(title="NeoQC — итоговый проект", version="3.0", lifespan=lifespan)
app.add_middleware(SessionMiddleware, secret_key=os.getenv("NEOQC_SECRET", secrets.token_hex(32)), same_site="strict", https_only=os.getenv("NEOQC_HTTPS") == "1")
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")
app.include_router(user_router, prefix="/users")
app.include_router(usability_router, prefix="/usability", dependencies=[Depends(current_user)])
for router, prefix in [(study_router,"/studies"), (qc_router,"/studies"), (dashboard_router,"/dashboard"), (jobs_router,"/jobs"), (ui_router,"/ui")]:
    app.include_router(router, prefix=prefix, dependencies=[Depends(current_user)])

@app.middleware("http")
async def log_requests(request: Request, call_next):
    response = await call_next(request)
    route = request.scope.get("route")
    logger.info("%s %s -> %s", request.method, getattr(route,"path","static"), response.status_code)
    return response

@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def home(request: Request):
    return templates.TemplateResponse(
        request=request, name="dashboard.html",
        context={"demo_hint": os.getenv("NEOQC_DEMO_HINT", "1") == "1"},
    )
