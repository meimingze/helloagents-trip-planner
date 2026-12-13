"""旅行规划API路由"""

from time import time
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException

from ...auth import SessionCookie, User, no_cache, optional_user, token_digest, verify_write
from ...models.schemas import (
    TripRequest,
    TripPlanResponse,
)
from ...agents.trip_planner_agent import get_trip_planner_agent
from ...storage import database, trip_values

router = APIRouter(prefix="/trip", tags=["旅行规划"])


@router.post(
    "/plan",
    response_model=TripPlanResponse,
    dependencies=[Depends(no_cache)],
    summary="生成旅行计划",
    description="根据用户输入的旅行需求,生成详细的旅行计划"
)
async def plan_trip(
    request: TripRequest,
    user: Annotated[User | None, Depends(optional_user)],
    token: SessionCookie = None,
    x_trip_request: Annotated[str | None, Header()] = None,
):
    """
    生成旅行计划

    Args:
        request: 旅行请求参数

    Returns:
        旅行计划响应
    """
    if user is not None:
        verify_write(x_trip_request)
    try:
        print(f"\n{'='*60}")
        print(f"📥 收到旅行规划请求:")
        print(f"   城市: {request.city}")
        print(f"   日期: {request.start_date} - {request.end_date}")
        print(f"   天数: {request.travel_days}")
        print(f"{'='*60}\n")

        # 获取Agent实例
        print("🔄 获取多智能体系统实例...")
        agent = get_trip_planner_agent()

        # 生成旅行计划
        print("🚀 开始生成旅行计划...")
        trip_plan = agent.plan_trip(request)

        print("✅ 旅行计划生成成功,准备返回响应\n")

    except Exception as e:
        print(f"❌ 生成旅行计划失败: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"生成旅行计划失败: {str(e)}"
        )

    history_id = None
    if user is not None and token is not None:
        with database() as connection:
            saved = connection.execute("""
                INSERT INTO trips (user_id, city, start_date, end_date, plan_json)
                SELECT users.id, ?, ?, ?, ?
                FROM sessions JOIN users ON users.id = sessions.user_id
                WHERE sessions.token_hash = ? AND sessions.expires_at > ?
                  AND users.id = ? AND users.is_active = 1
                RETURNING id
            """, (*trip_values(trip_plan), token_digest(token), int(time()), user.id)).fetchone()
        if saved:
            history_id = saved["id"]

    return TripPlanResponse(
        success=True, message="旅行计划生成成功", data=trip_plan, history_id=history_id,
    )


@router.get(
    "/health",
    summary="健康检查",
    description="检查旅行规划服务是否正常"
)
async def health_check():
    """健康检查"""
    try:
        # 检查Agent是否可用
        agent = get_trip_planner_agent()
        
        return {
            "status": "healthy",
            "service": "trip-planner",
            "agent_name": agent.agent.name,
            "tools_count": len(agent.agent.list_tools())
        }
    except Exception as e:
        raise HTTPException(
            status_code=503,
            detail=f"服务不可用: {str(e)}"
        )

