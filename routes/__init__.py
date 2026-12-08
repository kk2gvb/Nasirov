from .studies import study_router
from .qc import qc_router
from .users import user_router
from .dashboard import dashboard_router
from .jobs import jobs_router
from .ui import ui_router

__all__ = [
    "study_router", "qc_router", "user_router",
    "dashboard_router", "jobs_router", "ui_router",
]
