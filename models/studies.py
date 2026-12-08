from datetime import datetime, timezone
from pydantic import field_validator
from sqlmodel import Field, SQLModel


class StudyBase(SQLModel):
    sample_id: str = Field(index=True)
    patient_id: str = Field(index=True)
    material: str = "RNA"
    platform: str = "Illumina"


class Study(StudyBase, table=True):
    __tablename__ = "studies"

    id: int | None = Field(default=None, primary_key=True)
    status: str = Field(default="created", index=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class StudyCreate(StudyBase):
    @field_validator("sample_id", "patient_id", "material", "platform")
    @classmethod
    def nonempty(cls, value):
        if not value.strip():
            raise ValueError("Поле не может быть пустым")
        return value.strip()

    model_config = {
        "json_schema_extra": {
            "example": {
                "sample_id": "SAMPLE-001",
                "patient_id": "PATIENT-001",
                "material": "RNA",
                "platform": "Illumina NovaSeq",
            }
        }
    }


class StudyRead(StudyBase):
    id: int
    status: str
    created_at: datetime


class StudyUpdate(SQLModel):
    sample_id: str | None = None
    patient_id: str | None = None
    material: str | None = None
    platform: str | None = None
    status: str | None = None

    @field_validator("sample_id", "patient_id", "material", "platform", "status")
    @classmethod
    def nonempty(cls, value):
        if value is None or not value.strip():
            raise ValueError("Поле не может быть пустым")
        return value.strip()
