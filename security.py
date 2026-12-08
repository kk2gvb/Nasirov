import hashlib
import hmac
import secrets
from fastapi import Depends, HTTPException, Request
from sqlmodel import Session
from database.connection import get_session
from models.users import User


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 600_000)
    return f"pbkdf2_sha256${salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, salt, expected = stored.split("$")
        if scheme != "pbkdf2_sha256":
            return False
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 600_000)
        return hmac.compare_digest(actual.hex(), expected)
    except (ValueError, TypeError):
        return False


def current_user(request: Request, session: Session = Depends(get_session)) -> User:
    uid = request.session.get("user_id")
    user = session.get(User, uid) if isinstance(uid, int) else None
    if user is None:
        raise HTTPException(401, "Войдите в NeoQC")
    return user


def require_admin(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Требуется роль администратора")
    return user
