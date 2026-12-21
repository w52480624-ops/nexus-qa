from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
from datetime import UTC, datetime, timedelta
from pathlib import Path

from cryptography.fernet import Fernet
from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.models import QaSession, QaUser

_ITERATIONS = 240_000


def _key_file() -> Path:
    path = Path(settings.qa_secret_key_file)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_bytes(Fernet.generate_key())
        os.chmod(path, 0o600)
    return path


def _fernet() -> Fernet:
    return Fernet(_key_file().read_bytes().strip())


def encrypt_secret(value: str | None) -> str | None:
    if not value:
        return None
    return _fernet().encrypt(value.encode("utf-8")).decode("ascii")


def decrypt_secret(value: str | None) -> str | None:
    if not value:
        return None
    try:
        return _fernet().decrypt(value.encode("ascii")).decode("utf-8")
    except Exception:
        return None


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _ITERATIONS)
    salt_b64 = base64.b64encode(salt).decode("ascii")
    digest_b64 = base64.b64encode(digest).decode("ascii")
    return f"pbkdf2_sha256${_ITERATIONS}${salt_b64}${digest_b64}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        scheme, iterations, salt_b64, digest_b64 = encoded.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(digest_b64)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, int(iterations))
        return hmac.compare_digest(expected, actual)
    except Exception:
        return False


def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def current_user(request: Request, db: Session = Depends(get_db)) -> QaUser:
    token = request.cookies.get(settings.qa_session_cookie_name)
    if not token:
        raise HTTPException(status_code=401, detail="未登录")
    session = db.scalar(select(QaSession).where(QaSession.token_hash == token_hash(token)))
    if session is None or session.expires_at <= datetime.now(UTC):
        raise HTTPException(status_code=401, detail="会话已失效")
    user = db.get(QaUser, session.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="账号不可用")
    return user


def require_roles(*roles: str):
    def dependency(user: QaUser = Depends(current_user)) -> QaUser:
        if user.role != "admin" and user.role not in roles:
            raise HTTPException(status_code=403, detail="当前账号无此操作权限")
        return user

    return dependency


def create_session(db: Session, user: QaUser) -> str:
    token = new_session_token()
    db.add(
        QaSession(
            user_id=user.id,
            token_hash=token_hash(token),
            expires_at=datetime.now(UTC) + timedelta(hours=settings.qa_session_hours),
        )
    )
    return token
