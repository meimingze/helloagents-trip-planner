"""账户和个人行程历史接口。"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response

from ...auth import (
    COOKIE_NAME, Credentials, SessionCookie, User, hash_password, limit_auth_attempts,
    no_cache, require_user, rotate_session, token_digest, verify_password, verify_write,
)
from ...config import get_settings
from ...models.schemas import Page, TripPlan, TripSummary
from ...storage import PAGE_SIZE, TRIP_COLUMNS, database, page_result, trip_values

auth_router = APIRouter(prefix="/auth", tags=["账户"], dependencies=[Depends(no_cache)])
history_router = APIRouter(prefix="/history", tags=["行程历史"], dependencies=[Depends(no_cache)])

CurrentUser = Annotated[User, Depends(require_user)]
PageNumber = Annotated[int, Query(ge=1, le=100_000)]


@auth_router.post("/register", status_code=201, dependencies=[Depends(verify_write)])
def register(credentials: Credentials, request: Request, response: Response, previous: SessionCookie = None) -> User:
    limit_auth_attempts(request, "register", 10)
    password_hash = hash_password(credentials.password.get_secret_value())
    with database() as connection:
        row = connection.execute("""
            INSERT INTO users (username, password_hash) VALUES (?, ?)
            ON CONFLICT (username) DO NOTHING RETURNING id, username, role
        """, (credentials.username, password_hash)).fetchone()
        if row is None:
            raise HTTPException(409, "用户名已被使用")
        rotate_session(connection, row["id"], previous, response)
    return User(**dict(row))


@auth_router.post("/login", dependencies=[Depends(verify_write)])
def login(credentials: Credentials, request: Request, response: Response, previous: SessionCookie = None) -> User:
    limit_auth_attempts(request, "login", 20)
    with database() as connection:
        row = connection.execute("SELECT * FROM users WHERE username = ?", (credentials.username,)).fetchone()
    if not verify_password(credentials.password.get_secret_value(), row["password_hash"] if row else None):
        raise HTTPException(401, "用户名或密码错误")
    with database() as connection:
        connection.execute("BEGIN IMMEDIATE")
        active = connection.execute("SELECT is_active FROM users WHERE id = ?", (row["id"],)).fetchone()
        if not active or not active["is_active"]:
            raise HTTPException(403, "该账号已停用")
        rotate_session(connection, row["id"], previous, response)
    return User(**dict(row))


@auth_router.get("/me")
def me(user: CurrentUser) -> User:
    return user


@auth_router.post("/logout", status_code=204, dependencies=[Depends(verify_write)])
def logout(response: Response, token: SessionCookie = None):
    if token:
        with database() as connection:
            connection.execute("DELETE FROM sessions WHERE token_hash = ?", (token_digest(token),))
    response.delete_cookie(
        COOKIE_NAME, path="/api", httponly=True, secure=get_settings().session_cookie_secure, samesite="lax",
    )


@history_router.get("")
def list_history(user: CurrentUser, page: PageNumber = 1) -> Page[TripSummary]:
    with database() as connection:
        rows = connection.execute(
            f"SELECT {TRIP_COLUMNS} FROM trips WHERE user_id = ? ORDER BY id DESC LIMIT ? OFFSET ?",
            (user.id, PAGE_SIZE + 1, (page - 1) * PAGE_SIZE),
        ).fetchall()
    return page_result(rows)


@history_router.get("/{trip_id}")
def get_history_trip(trip_id: int, user: CurrentUser) -> TripPlan:
    with database() as connection:
        row = connection.execute(
            "SELECT plan_json FROM trips WHERE id = ? AND user_id = ?", (trip_id, user.id),
        ).fetchone()
    if row is None:
        raise HTTPException(404, "找不到该行程")
    return TripPlan.model_validate_json(row["plan_json"])


@history_router.put("/{trip_id}", status_code=204, dependencies=[Depends(verify_write)])
def update_history_trip(trip_id: int, plan: TripPlan, user: CurrentUser):
    with database() as connection:
        updated = connection.execute("""
            UPDATE trips SET city = ?, start_date = ?, end_date = ?, plan_json = ?
            WHERE id = ? AND user_id = ?
        """, (*trip_values(plan), trip_id, user.id))
        if not updated.rowcount:
            raise HTTPException(404, "找不到该行程")


@history_router.delete("/{trip_id}", status_code=204, dependencies=[Depends(verify_write)])
def delete_history_trip(trip_id: int, user: CurrentUser):
    with database() as connection:
        deleted = connection.execute("DELETE FROM trips WHERE id = ? AND user_id = ?", (trip_id, user.id))
        if not deleted.rowcount:
            raise HTTPException(404, "找不到该行程")


