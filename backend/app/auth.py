"""密码哈希及服务端会话。"""

from hashlib import scrypt, sha256
from secrets import compare_digest, token_bytes, token_urlsafe
from threading import BoundedSemaphore
from time import time
from typing import Annotated, Literal

from fastapi import Cookie, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel, Field, SecretStr, field_validator

from .config import get_settings
from .storage import database

COOKIE_NAME = "trip_session"
SESSION_SECONDS = 7 * 24 * 60 * 60
PASSWORD_WORKERS = BoundedSemaphore(4)


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=32, pattern=r"^[\p{L}\p{N}_-]+$")
    password: SecretStr = Field(min_length=12, max_length=128)

    @field_validator("username", mode="before")
    @classmethod
    def normalize_username(cls, value):
        return value.strip().lower() if isinstance(value, str) else value


class User(BaseModel):
    id: int
    username: str
    role: Literal["user", "admin"]


def password_digest(password: str, salt: bytes) -> bytes:
    with PASSWORD_WORKERS:
        return scrypt(password.encode(), salt=salt, n=2**15, r=8, p=3, maxmem=64 * 1024**2)


def hash_password(password: str) -> str:
    salt = token_bytes(16)
    return f"{salt.hex()}:{password_digest(password, salt).hex()}"


def verify_password(password: str, stored: str | None) -> bool:
    salt_hex, digest_hex = stored.split(":") if stored else ("00" * 16, "00" * 64)
    matches = compare_digest(password_digest(password, bytes.fromhex(salt_hex)), bytes.fromhex(digest_hex))
    return stored is not None and matches


def limit_auth_attempts(request: Request, action: str, limit: int):
    now = int(time())
    window = now // 600 * 600
    source = request.client.host if request.client else "unknown"
    with database() as connection:
        connection.execute("DELETE FROM auth_attempts WHERE window_start < ?", (window,))
        row = connection.execute("""
            INSERT INTO auth_attempts (action, source, window_start, attempts) VALUES (?, ?, ?, 1)
            ON CONFLICT (action, source) DO UPDATE SET attempts = attempts + 1
            RETURNING attempts
        """, (action, source, window)).fetchone()
    if row["attempts"] > limit:
        raise HTTPException(429, "操作过于频繁，请稍后重试", headers={"Retry-After": str(window + 600 - now)})


def token_digest(token: str) -> str:
    return sha256(token.encode()).hexdigest()


SessionCookie = Annotated[str | None, Cookie(alias=COOKIE_NAME)]


def rotate_session(connection, user_id: int, previous: str | None, response: Response):
    token = token_urlsafe(32)
    now = int(time())
    connection.execute("DELETE FROM sessions WHERE expires_at <= ? OR token_hash = ?",
                       (now, token_digest(previous or "")))
    connection.execute(
        "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
        (token_digest(token), user_id, now + SESSION_SECONDS),
    )
    response.set_cookie(
        COOKIE_NAME, token, max_age=SESSION_SECONDS, path="/api", httponly=True,
        secure=get_settings().session_cookie_secure, samesite="lax",
    )


def optional_user(token: SessionCookie = None) -> User | None:
    if not token:
        return None
    with database() as connection:
        row = connection.execute("""
            SELECT users.id, users.username, users.role
            FROM sessions JOIN users ON users.id = sessions.user_id
            WHERE sessions.token_hash = ? AND sessions.expires_at > ? AND users.is_active = 1
        """, (token_digest(token), int(time()))).fetchone()
    return User(**dict(row)) if row else None


def require_user(user: Annotated[User | None, Depends(optional_user)]) -> User:
    if user is None:
        raise HTTPException(401, "请先登录")
    return user


def require_admin(user: Annotated[User, Depends(require_user)]) -> User:
    if user.role != "admin":
        raise HTTPException(403, "需要管理员权限")
    return user


def verify_write(x_trip_request: Annotated[str | None, Header()] = None):
    if x_trip_request != "1":
        raise HTTPException(403, "请求校验失败")


def no_cache(response: Response):
    response.headers["Cache-Control"] = "no-store"
