"""后台总览、账号管理和行程查询。"""

from typing import Annotated, Generic, Literal, TypeVar

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, StrictBool

from ...auth import User, no_cache, require_admin, verify_write
from ...models.schemas import Page, TripSummary
from ...storage import PAGE_SIZE, database

router = APIRouter(prefix="/admin", tags=["后台管理"], dependencies=[Depends(no_cache), Depends(require_admin)])

PageNumber = Annotated[int, Query(ge=1, le=100_000)]
Search = Annotated[str, Query(max_length=100)]
Item = TypeVar("Item")

TRIPS_FROM = "FROM trips JOIN users ON users.id = trips.user_id"
TRIPS_FIELDS = "trips.id, trips.city, trips.start_date, trips.end_date, trips.created_at, users.username"
USERS_FIELDS = """
    users.id, users.username, users.role, users.is_active, users.created_at,
    (SELECT COUNT(*) FROM trips WHERE trips.user_id = users.id) AS trip_count
"""


class AdminTrip(TripSummary):
    username: str


class AdminUser(User):
    is_active: bool
    created_at: str
    trip_count: int


class AdminPage(Page[Item], Generic[Item]):
    total: int
    page_size: int = PAGE_SIZE


class AdminOverview(BaseModel):
    total_users: int
    suspended_users: int
    total_trips: int
    recent_users: list[AdminUser]
    recent_trips: list[AdminTrip]


class UserStatus(BaseModel):
    is_active: StrictBool


@router.get("/overview", summary="查看后台总览", description="返回账号、停用账号和行程的总数，并列出最近 5 条记录。")
def overview() -> AdminOverview:
    with database() as connection:
        connection.execute("BEGIN")
        counts = connection.execute("""
            SELECT COUNT(*) AS total_users,
                   COUNT(CASE WHEN is_active = 0 THEN 1 END) AS suspended_users,
                   (SELECT COUNT(*) FROM trips) AS total_trips
            FROM users
        """).fetchone()
        users = connection.execute(f"SELECT {USERS_FIELDS} FROM users ORDER BY id DESC LIMIT 5").fetchall()
        trips = connection.execute(
            f"SELECT {TRIPS_FIELDS} {TRIPS_FROM} ORDER BY trips.id DESC LIMIT 5"
        ).fetchall()
    return AdminOverview.model_validate({
        **dict(counts),
        "recent_users": [dict(row) for row in users],
        "recent_trips": [dict(row) for row in trips],
    })


def paginated_records(fields: str, source: str, order_key: str, conditions: list[str], params: list, page: int):
    # SQL 片段由各路由固定定义，用户输入仅作为查询参数传递。
    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    offset = (page - 1) * PAGE_SIZE
    with database() as connection:
        connection.create_function("casefold", 1, str.casefold, deterministic=True)
        connection.execute("BEGIN")
        total = connection.execute(f"SELECT COUNT(*) {source} {where}", params).fetchone()[0]
        rows = connection.execute(
            f"SELECT {fields} {source} {where} ORDER BY {order_key} DESC LIMIT ? OFFSET ?",
            (*params, PAGE_SIZE, offset),
        ).fetchall()
    return {
        "items": [dict(row) for row in rows],
        "total": total,
        "has_more": offset + PAGE_SIZE < total,
    }


@router.get("/users", summary="查询用户列表", description="按用户名、角色或账号状态筛选，按注册顺序倒序分页。")
def list_users(
    page: PageNumber = 1,
    q: Search = "",
    role: Literal["user", "admin"] | None = None,
    status: Literal["active", "suspended"] | None = None,
) -> AdminPage[AdminUser]:
    conditions = []
    params = []
    if q.strip():
        conditions.append("instr(casefold(users.username), ?) > 0")
        params.append(q.strip().casefold())
    if role is not None:
        conditions.append("users.role = ?")
        params.append(role)
    if status is not None:
        conditions.append("users.is_active = ?")
        params.append(status == "active")
    return paginated_records(USERS_FIELDS, "FROM users", "users.id", conditions, params, page)


@router.patch(
    "/users/{user_id}", status_code=204, dependencies=[Depends(verify_write)],
    summary="启用或停用普通账号", description="停用时撤销该账号的会话并保留历史行程。",
)
def set_user_status(user_id: int, status: UserStatus):
    with database() as connection:
        updated = connection.execute(
            "UPDATE users SET is_active = ? WHERE id = ? AND role = 'user'", (status.is_active, user_id),
        )
        if not updated.rowcount:
            raise HTTPException(404, "找不到可管理的普通账号")
        if not status.is_active:
            connection.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))


@router.get("/trips", summary="查询行程概要", description="按目的地或用户名搜索，也可限定所属账号。结果按保存顺序倒序分页。")
def list_all_trips(
    page: PageNumber = 1,
    q: Search = "",
    owner: Annotated[str, Query(max_length=32)] = "",
) -> AdminPage[AdminTrip]:
    conditions = []
    params = []
    if owner.strip():
        conditions.append("users.username = ?")
        params.append(owner.strip().lower())
    if q.strip():
        conditions.append("(instr(casefold(trips.city), ?) > 0 OR instr(casefold(users.username), ?) > 0)")
        params.extend([q.strip().casefold()] * 2)
    return paginated_records(TRIPS_FIELDS, TRIPS_FROM, "trips.id", conditions, params, page)
