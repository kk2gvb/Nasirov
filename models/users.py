from typing import Literal
from pydantic import EmailStr

UserRole = Literal["laboratory_technician", "bioinformatician", "admin"]
from sqlmodel import Field, SQLModel


class UserBase(SQLModel):
    email: EmailStr
    role: UserRole = "bioinformatician"


class User(UserBase, table=True):
    __tablename__ = "users"

    id: int | None = Field(default=None, primary_key=True)
    email: str = Field(index=True, unique=True)
    role: str = Field(default="bioinformatician")
    password: str


class UserCreate(UserBase):
    password: str

    model_config = {
        "json_schema_extra": {
            "example": {
                "email": "denis@example.com",
                "password": "study-password",
                "role": "bioinformatician",
            }
        }
    }


class UserPublic(UserBase):
    id: int


class UserSignIn(SQLModel):
    email: EmailStr
    password: str


class UserRoleUpdate(SQLModel):
    role: UserRole
