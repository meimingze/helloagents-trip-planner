"""旅行规划API路由"""

from logging import getLogger
from time import time
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException

from ...auth import SessionCookie, User, no_cache, optional_user, token_digest, verify_write
from ...models.schemas import (
    TripRequest,
    TripPlanResponse,
)
from ...agents.trip_planner_agent import TripPlanningUnavailable, get_trip_planner_agent
from ...services.trip_budget import recalculate_trip_budget
from ...services.trip_estimates import fill_reference_estimates
from ...services.trip_privacy import sanitize_trip_plan
from ...storage import database, trip_values

router = APIRouter(prefix="/trip", tags=["旅行规划"])
logger = getLogger(__name__)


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
    save_to_history: bool = True,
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
        trip_plan = get_trip_planner_agent().plan_trip(request)
        trip_plan.planning_request = request
        fill_reference_estimates(trip_plan, request)
        recalculate_trip_budget(trip_plan)
        trip_plan = sanitize_trip_plan(trip_plan)

    except TripPlanningUnavailable as error:
        raise HTTPException(status_code=503, detail="暂时无法获取该城市的景点，请核对城市名称或稍后重试") from error
    except Exception as error:
        logger.error("生成旅行计划失败 (%s)", type(error).__name__)
        raise HTTPException(
            status_code=500,
            detail="生成旅行计划失败，请稍后重试"
        ) from None

    history_id = None
    if save_to_history and user is not None and token is not None:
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
            "agent_name": "行程规划专家",
            "tools_count": len(agent.amap_tool.get_expanded_tools()),
        }
    except Exception as error:
        logger.warning("行程服务检查失败 (%s)", type(error).__name__)
        raise HTTPException(status_code=503, detail="行程规划服务暂不可用") from None

