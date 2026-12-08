from pathlib import Path
import os
from sqlalchemy import event
from sqlmodel import SQLModel, Session, create_engine

from models.qc import Job, QCResult 
from models.studies import Study 
from models.users import User 

DATABASE_FILE = os.getenv("NEOQC_DB", str(Path(__file__).resolve().parents[1] / "neoqc.db"))
DATABASE_URL = f"sqlite:///{DATABASE_FILE}"

connect_args = {"check_same_thread": False}
engine = create_engine(
    DATABASE_URL,
    echo=False,
    connect_args=connect_args,
)


@event.listens_for(engine, "connect")
def enable_foreign_keys(dbapi_connection, _):
    dbapi_connection.execute("PRAGMA foreign_keys=ON")


def create_db_and_tables() -> None:
    SQLModel.metadata.create_all(engine)


def get_session():
    with Session(engine) as session:
        yield session
