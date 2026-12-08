from sqlalchemy import Column, JSON
from sqlmodel import Field, SQLModel


class QCResult(SQLModel, table=True):
    __tablename__ = "qc_results"

    id: int | None = Field(default=None, primary_key=True)
    study_id: int = Field(foreign_key="studies.id", index=True)
    sample_id: str = Field(index=True)
    status: str = Field(default="PENDING", index=True)
    mean_quality: float | None = None
    gc_percent: float | None = None
    adapters_percent: float | None = None
    warnings: list[str] = Field(default_factory=list, sa_column=Column(JSON))


class Job(SQLModel, table=True):
    __tablename__ = "jobs"

    id: int | None = Field(default=None, primary_key=True)
    study_id: int = Field(foreign_key="studies.id", index=True)
    sample_id: str = Field(index=True)
    state: str = Field(default="queued", index=True)
