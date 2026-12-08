from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlmodel import Session, select
from sqlalchemy.exc import IntegrityError
from security import current_user, require_admin, hash_password, verify_password

from database.connection import get_session
from models.users import User, UserCreate, UserPublic, UserRoleUpdate, UserSignIn

user_router = APIRouter(tags=["Users + SQLite"])


@user_router.get("", response_model=list[UserPublic], dependencies=[Depends(require_admin)])
async def get_users(session: Session = Depends(get_session)):
    return session.exec(select(User)).all()


@user_router.post("/signup", status_code=status.HTTP_201_CREATED, response_model=UserPublic, dependencies=[Depends(require_admin)])
async def signup(
    data: UserCreate,
    session: Session = Depends(get_session),
):
    existing = session.exec(select(User).where(User.email == str(data.email).lower())).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Пользователь с таким email уже существует.",
        )

    user = User(
        email=str(data.email).lower(),
        password=hash_password(data.password),
        role=data.role,
    )
    session.add(user)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(409, "Пользователь уже существует")
    session.refresh(user)
    return user


@user_router.post("/signin")
async def signin(
    data: UserSignIn,
    request: Request,
    session: Session = Depends(get_session),
):
    user = session.exec(select(User).where(User.email == str(data.email).lower())).first()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Пользователь не найден.",
        )
    if not verify_password(data.password, user.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверные учетные данные.",
        )

    request.session.clear()
    request.session["user_id"] = user.id
    return {
        "message": "Денис, вход в NeoQC выполнен успешно.",
        "user_id": user.id,
        "role": user.role,
    }


@user_router.put("/{user_id}/role", response_model=UserPublic, dependencies=[Depends(require_admin)])
async def update_role(
    user_id: int,
    data: UserRoleUpdate,
    session: Session = Depends(get_session),
):
    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Пользователь не найден.")

    if user.role == "admin" and data.role != "admin":
        raise HTTPException(409, "Нельзя понизить роль администратора в учебной версии")
    user.role = data.role
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


@user_router.delete("/{user_id}", dependencies=[Depends(require_admin)])
async def delete_user(
    user_id: int,
    session: Session = Depends(get_session),
):
    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Пользователь не найден.")

    if user.role == "admin":
        raise HTTPException(409, "Нельзя удалить администратора в учебной версии")
    email = user.email
    session.delete(user)
    session.commit()
    return {"message": f"Пользователь {email} удалён из SQLite."}


@user_router.get("/me", response_model=UserPublic)
def me(user: User = Depends(current_user)):
    return user


@user_router.post("/signout")
def signout(request: Request):
    request.session.clear()
    return {"message": "Выход выполнен"}
