"""多智能体旅行规划系统"""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from itertools import zip_longest
from math import ceil

from hello_agents import SimpleAgent
from ..services.amap_service import get_amap_mcp_tool
from ..services.llm_service import get_llm
from ..models.schemas import TripRequest, TripPlan, DayPlan, Attraction
from ..services.trip_budget import recalculate_trip_budget
from ..services.trip_estimates import fill_reference_estimates, reference_costs, ticket_allowance
from ..services.trip_places import (
    POI_PAGE_SIZE, complete_lodging_and_meals, has_hotel, has_meal, preserve_recommendations, search_city_pois,
)

INTEREST_SEARCH = {
    "历史文化": "博物馆",
    "自然风光": "风景区",
    "美食": "美食街",
    "购物": "步行街",
    "艺术": "美术馆",
    "休闲": "公园",
}

# ============ Agent提示词 ============

ATTRACTION_AGENT_PROMPT = """你是景点搜索专家。你的任务是根据城市和用户偏好搜索合适的景点。

**重要提示:**
你必须使用工具来搜索景点!不要自己编造景点信息!

**工具调用格式:**
使用maps_text_search工具时,必须严格按照以下格式:
`[TOOL_CALL:amap_maps_text_search:keywords=景点关键词,city=城市名]`

**示例:**
用户: "搜索北京的历史文化景点"
你的回复: [TOOL_CALL:amap_maps_text_search:keywords=历史文化,city=北京]

用户: "搜索上海的公园"
你的回复: [TOOL_CALL:amap_maps_text_search:keywords=公园,city=上海]

**注意:**
1. 必须使用工具,不要直接回答
2. 格式必须完全正确,包括方括号和冒号
3. 参数用逗号分隔
"""

WEATHER_AGENT_PROMPT = """你是天气查询专家。你的任务是查询指定城市的天气信息。

**重要提示:**
你必须使用工具来查询天气!不要自己编造天气信息!

**工具调用格式:**
使用maps_weather工具时,必须严格按照以下格式:
`[TOOL_CALL:amap_maps_weather:city=城市名]`

**示例:**
用户: "查询北京天气"
你的回复: [TOOL_CALL:amap_maps_weather:city=北京]

用户: "上海的天气怎么样"
你的回复: [TOOL_CALL:amap_maps_weather:city=上海]

**注意:**
1. 必须使用工具,不要直接回答
2. 格式必须完全正确,包括方括号和冒号
"""

HOTEL_AGENT_PROMPT = """你是酒店推荐专家。你的任务是根据城市和景点位置推荐合适的酒店。

**重要提示:**
你必须使用工具来搜索酒店!不要自己编造酒店信息!

**工具调用格式:**
使用maps_text_search工具搜索酒店时,必须严格按照以下格式:
`[TOOL_CALL:amap_maps_text_search:keywords=酒店,city=城市名]`

**示例:**
用户: "搜索北京的酒店"
你的回复: [TOOL_CALL:amap_maps_text_search:keywords=酒店,city=北京]

**注意:**
1. 必须使用工具,不要直接回答
2. 格式必须完全正确,包括方括号和冒号
3. 关键词使用"酒店"或"宾馆"
"""

PLANNER_AGENT_PROMPT = """你是行程规划专家。你的任务是根据景点信息和天气信息,生成详细的旅行计划。

请严格按照以下JSON格式返回旅行计划:
```json
{
  "city": "城市名称",
  "start_date": "YYYY-MM-DD",
  "end_date": "YYYY-MM-DD",
  "days": [
    {
      "date": "YYYY-MM-DD",
      "day_index": 0,
      "description": "第1天行程概述",
      "transportation": "交通方式",
      "transportation_cost": 20,
      "accommodation": "住宿类型",
      "hotel": {
        "name": "酒店名称",
        "address": "酒店地址",
        "location": {"longitude": 116.397128, "latitude": 39.916527},
        "price_range": "300-500元",
        "rating": "4.5",
        "distance": "距离景点2公里",
        "type": "经济型酒店",
        "estimated_cost": 400
      },
      "attractions": [
        {
          "name": "景点名称",
          "address": "详细地址",
          "location": {"longitude": 116.397128, "latitude": 39.916527},
          "visit_duration": 120,
          "description": "景点详细描述",
          "category": "景点类别",
          "ticket_price": 60
        }
      ],
      "meals": [
        {"type": "breakfast", "name": "早餐推荐", "description": "早餐描述", "estimated_cost": 30},
        {"type": "lunch", "name": "午餐推荐", "description": "午餐描述", "estimated_cost": 50},
        {"type": "dinner", "name": "晚餐推荐", "description": "晚餐描述", "estimated_cost": 80}
      ]
    }
  ],
  "weather_info": [
    {
      "date": "YYYY-MM-DD",
      "day_weather": "晴",
      "night_weather": "多云",
      "day_temp": 25,
      "night_temp": 15,
      "wind_direction": "南风",
      "wind_power": "1-3级"
    }
  ],
  "overall_suggestions": "总体建议"
}
```

**重要提示:**
1. weather_info 只填已查询到的行程日期预报，缺少预报时返回空数组，不编造天气
2. 温度必须是纯数字(不要带°C等单位)
3. 每天安排2-3个景点
4. 考虑景点之间的距离和游览时间
5. 每天必须包含早中晚三餐
6. 提供实用的旅行建议
7. 费用使用整元估算。门票按每人、餐饮按每人每餐、酒店按每间每晚、交通按当日人均市内交通填写。
8. 免费项目填 0，无法合理估算的项目填 null。只给需要住宿的夜晚推荐酒店，返程当天的 hotel 填 null。
"""


class TripPlanningUnavailable(RuntimeError):
    """无法获得可用的行程景点。"""


class MultiAgentTripPlanner:
    """多智能体旅行规划系统"""

    def __init__(self):
        """初始化多智能体系统"""
        print("🔄 开始初始化多智能体旅行规划系统...")

        try:
            self.llm = get_llm()

            # 创建共享的MCP工具(只创建一次)
            print("  - 创建共享MCP工具...")
            self.amap_tool = get_amap_mcp_tool()
            self.amap_tool.expandable = True

            # 创建景点搜索Agent
            print("  - 创建景点搜索Agent...")
            self.attraction_agent = self._new_attraction_agent()

            # 创建天气查询Agent
            print("  - 创建天气查询Agent...")
            self.weather_agent = SimpleAgent(
                name="天气查询专家",
                llm=self.llm,
                system_prompt=WEATHER_AGENT_PROMPT
            )
            self.weather_agent.add_tool(self.amap_tool)

            # 创建酒店推荐Agent
            print("  - 创建酒店推荐Agent...")
            self.hotel_agent = SimpleAgent(
                name="酒店推荐专家",
                llm=self.llm,
                system_prompt=HOTEL_AGENT_PROMPT
            )
            self.hotel_agent.add_tool(self.amap_tool)

            # 创建行程规划Agent(不需要工具)
            print("  - 创建行程规划Agent...")
            self.planner_agent = SimpleAgent(
                name="行程规划专家",
                llm=self.llm,
                system_prompt=PLANNER_AGENT_PROMPT
            )

            print(f"✅ 多智能体系统初始化成功")
            print(f"   景点搜索Agent: {len(self.attraction_agent.list_tools())} 个工具")
            print(f"   天气查询Agent: {len(self.weather_agent.list_tools())} 个工具")
            print(f"   酒店推荐Agent: {len(self.hotel_agent.list_tools())} 个工具")

        except Exception as e:
            print(f"❌ 多智能体系统初始化失败: {str(e)}")
            import traceback
            traceback.print_exc()
            raise
    
    def _new_attraction_agent(self) -> SimpleAgent:
        agent = SimpleAgent(name="景点搜索专家", llm=self.llm, system_prompt=ATTRACTION_AGENT_PROMPT)
        agent.add_tool(self.amap_tool)
        return agent

    def plan_trip(self, request: TripRequest) -> TripPlan:
        """
        使用多智能体协作生成旅行计划

        Args:
            request: 旅行请求

        Returns:
            旅行计划
        """
        has_custom_requirements = bool((request.free_text_input or "").strip())
        personalized = False
        try:
            print(f"\n{'='*60}")
            print(f"🚀 开始多智能体协作规划旅行...")
            print(f"目的地: {request.city}")
            print(f"日期: {request.start_date} 至 {request.end_date}")
            print(f"天数: {request.travel_days}天")
            print(f"偏好: {', '.join(request.preferences) if request.preferences else '无'}")
            print(f"{'='*60}\n")

            # 步骤1: 景点搜索Agent搜索景点
            print("📍 步骤1: 搜索景点...")
            attraction_query = self._build_attraction_query(request)
            attraction_agent = self._new_attraction_agent() if has_custom_requirements else self.attraction_agent
            attraction_response = attraction_agent.run(attraction_query)
            print("景点搜索完成\n")

            # 步骤2: 天气查询Agent查询天气
            print("🌤️  步骤2: 查询天气...")
            weather_query = f"请查询{request.city}的天气信息"
            weather_response = self._run_supplemental_search(self.weather_agent, weather_query, has_custom_requirements)
            print(f"天气查询结果: {weather_response[:200]}...\n")

            # 步骤3: 酒店推荐Agent搜索酒店
            print("🏨 步骤3: 搜索酒店...")
            hotel_query = f"请搜索{request.city}的{request.accommodation}酒店"
            hotel_response = self._run_supplemental_search(self.hotel_agent, hotel_query, has_custom_requirements)
            print(f"酒店搜索结果: {hotel_response[:200]}...\n")

            # 步骤4: 行程规划Agent整合信息生成计划
            print("📋 步骤4: 生成行程计划...")
            planner_query = self._build_planner_query(request, attraction_response, weather_response, hotel_response)
            if has_custom_requirements:
                planner_response = self.llm.invoke([
                    {"role": "system", "content": PLANNER_AGENT_PROMPT},
                    {"role": "user", "content": planner_query},
                ])
            else:
                planner_response = self.planner_agent.run(planner_query)
            # 解析最终计划
            trip_plan = self._parse_response(planner_response, request)

            print(f"{'='*60}")
            print(f"✅ 旅行计划生成完成!")
            print(f"{'='*60}\n")
            trip_plan = self._apply_preferences_and_budget(trip_plan, request)
            personalized = has_custom_requirements

        except Exception as e:
            print(f"模型方案不可用，改用景点搜索：{type(e).__name__}")
            trip_plan = self._create_fallback_plan(request)
            if has_custom_requirements:
                trip_plan.overall_suggestions = (
                    "本次未能生成包含「其他要求」的行程，以下为通用参考方案。\n"
                    f"{trip_plan.overall_suggestions}"
                )

        complete_lodging_and_meals(trip_plan, request, preserve_named=personalized)
        fill_reference_estimates(trip_plan, request)
        recalculate_trip_budget(trip_plan, request)
        return trip_plan

    @staticmethod
    def _run_supplemental_search(agent: SimpleAgent, query: str, allow_missing: bool) -> str:
        try:
            return agent.run(query)
        except Exception:
            if not allow_missing:
                raise
            return "资料暂不可用，请勿编造。"
    
    def _build_attraction_query(self, request: TripRequest) -> str:
        """让景点搜索覆盖所有所选兴趣。"""
        topics = list(dict.fromkeys(INTEREST_SEARCH.get(preference, preference) for preference in request.preferences))
        keywords = "、".join(topics) or "景点"
        budget = f"全团预算为 {request.budget_limit} 元。" if request.budget_limit is not None else ""
        query = (
            f"使用 amap_maps_text_search 工具在{request.city}分别搜索以下主题：{keywords}。"
            f"{budget} 同时保留有代表性的低收费游览选项。"
            "每个主题使用独立的关键词查询，给出景点名称、地址、经纬度和主题。"
        )
        requirements = (request.free_text_input or "").strip()
        if requirements:
            query += (
                "\n根据以下游客要求补充景点候选。优先单独搜索明确点名的公开地点，"
                "并考虑想体验或想避开的活动。工具参数只使用公开地名和景点类别，勿提交个人信息。"
                f"\n游客要求：{json.dumps(requirements, ensure_ascii=False)}"
            )
        return query

    def _build_planner_query(self, request: TripRequest, attractions: str, weather: str, hotels: str = "") -> str:
        """构建行程规划查询"""
        query = f"""请根据以下信息生成{request.city}的{request.travel_days}天旅行计划:

**基本信息:**
- 城市: {request.city}
- 日期: {request.start_date} 至 {request.end_date}
- 天数: {request.travel_days}天
- 人数: {request.party_size}人
- 全团预算上限: {f'{request.budget_limit}元' if request.budget_limit is not None else '未指定'}
- 交通方式: {request.transportation}
- 住宿: {request.accommodation}
- 偏好: {', '.join(request.preferences) if request.preferences else '无'}

**景点信息:**
{attractions}

**天气信息:**
{weather}

**酒店信息:**
{hotels}

**要求:**
1. 每天安排2-3个景点
2. 每天必须包含早中晚三餐
3. 只安排返程前的住宿，按每间最多两人核算，优先选择符合全团预算的方案。
4. 考虑景点之间的距离和交通方式，交通估算仅包含当地交通。
5. 返回完整 JSON，使用景点资料中的真实经纬度，不使用示例坐标。
6. 综合所有已选兴趣，费用较紧时优先安排低收费景点。输出每一天的景点、餐饮、交通和过夜住宿单价。
"""
        requirements = (request.free_text_input or "").strip()
        if requirements:
            query += (
                f"\n**游客的其他要求：** {json.dumps(requirements, ensure_ascii=False)}\n"
                "把这些要求落实到每日景点及其顺序、交通、住宿或餐饮等对应字段。"
                "例如指定地点要出现在当天景点中，避开的项目不要安排，节奏要求要反映在景点数量和游览时长中。"
                "如有要求与预算、日期或可核实的地点信息冲突，在 overall_suggestions 中说明具体冲突和替代安排。"
                "只描述必要的行程安排，不复述游客提供的个人信息。"
            )

        return query
    
    def _parse_response(self, response: str, request: TripRequest) -> TripPlan:
        """
        解析Agent响应
        
        Args:
            response: Agent响应文本
            request: 原始请求
            
        Returns:
            旅行计划
        """
        try:
            # 尝试从响应中提取JSON
            # 查找JSON代码块
            if "```json" in response:
                json_start = response.find("```json") + 7
                json_end = response.find("```", json_start)
                json_str = response[json_start:json_end].strip()
            elif "```" in response:
                json_start = response.find("```") + 3
                json_end = response.find("```", json_start)
                json_str = response[json_start:json_end].strip()
            elif "{" in response and "}" in response:
                # 直接查找JSON对象
                json_start = response.find("{")
                json_end = response.rfind("}") + 1
                json_str = response[json_start:json_end]
            else:
                raise ValueError("响应中未找到JSON数据")
            
            # 解析JSON
            data = json.loads(json_str)
            
            # 转换为TripPlan对象
            trip_plan = TripPlan(**data)
            if len(trip_plan.days) != request.travel_days or any(not day.attractions for day in trip_plan.days):
                raise ValueError("每日行程缺失")
            first_day = date.fromisoformat(request.start_date)
            for index, day in enumerate(trip_plan.days):
                day.date = (first_day + timedelta(days=index)).isoformat()
                day.day_index = index
                if request.transportation == "自驾" and "自驾" not in day.transportation:
                    day.transportation = request.transportation
                    day.transportation_cost = None
            trip_plan.city = request.city
            trip_plan.start_date = request.start_date
            trip_plan.end_date = request.end_date
            return trip_plan
        except (TypeError, ValueError) as error:
            raise ValueError("无法解析行程方案") from error
    
    def _apply_preferences_and_budget(self, plan: TripPlan, request: TripRequest) -> TripPlan:
        preferred = self._search_preferences(request)
        current_matches = self._label_preferences(plan, preferred)
        fill_reference_estimates(plan, request)
        recalculate_trip_budget(plan, request)
        if (request.free_text_input or "").strip():
            # 通用候选无法核对自由文本约束。保留个性化安排，照常计算并显示预算差额。
            return plan

        missing_meals = any(not any(has_meal(meal) for meal in day.meals) for day in plan.days)
        missing_hotel = any(not has_hotel(day.hotel) for day in plan.days[:-1])
        missing_interests = any(spots and preference not in current_matches for preference, spots in preferred.items())
        over_budget = request.budget_limit is not None and plan.budget.total > request.budget_limit
        incomplete_plan = missing_meals or missing_hotel
        if not incomplete_plan and not missing_interests and not over_budget:
            return plan
        try:
            alternative = self._create_fallback_plan(request, preferred)
        except TripPlanningUnavailable:
            return plan

        preserve_recommendations(plan, alternative)
        fill_reference_estimates(alternative, request)
        recalculate_trip_budget(alternative, request)
        alternative_matches = self._label_preferences(alternative, preferred)
        cheaper = alternative.budget.total < plan.budget.total
        fits_budget = request.budget_limit is None or alternative.budget.total <= request.budget_limit
        if not incomplete_plan and not (
            (over_budget and cheaper) or (len(alternative_matches) > len(current_matches) and (fits_budget or cheaper))
        ):
            return plan
        alternative.weather_info = plan.weather_info
        return alternative

    @staticmethod
    def _search_attractions(city: str, keyword: str | None, *, page: int = 1) -> list[Attraction]:
        return [
            Attraction(name=place.name, address=place.address, location=place.location, poi_id=place.id,
                       category=place.type or "景点", visit_duration=90,
                       description="景点信息来自高德地图，游览时长为估算。")
            for place in search_city_pois(city, keyword, types=None if keyword else "110000", page=page)
        ]

    @staticmethod
    def _search_preferences(request: TripRequest) -> dict[str, list[Attraction]]:
        interests = list(dict.fromkeys(preference for preference in request.preferences
                                      if preference in INTEREST_SEARCH))
        if not interests:
            return {}
        with ThreadPoolExecutor(max_workers=4) as pool:
            matches = pool.map(lambda interest: MultiAgentTripPlanner._search_attractions(
                request.city, INTEREST_SEARCH[interest],
            ), interests)
            return dict(zip(interests, matches))

    @staticmethod
    def _label_preferences(plan: TripPlan, preferred: dict[str, list[Attraction]]) -> set[str]:
        locations = {
            interest: {key for spot in spots for key in (spot.poi_id, spot.name.strip()) if key}
            for interest, spots in preferred.items()
        }
        matches = set()
        for day in plan.days:
            for spot in day.attractions:
                spot.matched_preferences = [
                    interest for interest, keys in locations.items()
                    if spot.poi_id in keys or spot.name.strip() in keys
                ]
                matches.update(spot.matched_preferences)
        return matches

    @staticmethod
    def _create_fallback_plan(request: TripRequest, preferred: dict[str, list[Attraction]] | None = None) -> TripPlan:
        """按兴趣和可用门票预算选择真实地点，使用参考价格补全开支。"""
        if preferred is None:
            preferred = MultiAgentTripPlanner._search_preferences(request)
        candidates = {}
        for matches in zip_longest(*preferred.values()):
            for attraction in matches:
                if attraction is not None:
                    candidates.setdefault(attraction.poi_id, attraction)
        for attraction in MultiAgentTripPlanner._search_attractions(request.city, None):
            candidates.setdefault(attraction.poi_id, attraction)

        target_count = request.travel_days * 2
        for page in range(2, ceil(target_count / POI_PAGE_SIZE) + 1):
            if len(candidates) >= target_count:
                break
            city_results = MultiAgentTripPlanner._search_attractions(request.city, None, page=page)
            if not city_results:
                break
            for attraction in city_results:
                candidates.setdefault(attraction.poi_id, attraction)

        if len(candidates) < request.travel_days:
            raise TripPlanningUnavailable()

        attractions = list(candidates.values())
        if request.budget_limit is None:
            attractions = attractions[:target_count]
        else:
            prices = reference_costs(request)
            base_cost = (
                request.travel_days * request.party_size * (sum(prices.meals) + prices.transit)
                + (request.travel_days - 1) * ((request.party_size + 1) // 2) * prices.room
            )
            available = max(0, request.budget_limit - base_cost) // request.party_size
            per_stop = available // request.travel_days
            affordable = [item for item in attractions if ticket_allowance(item) <= per_stop]
            higher_cost = sorted(
                (item for item in attractions if ticket_allowance(item) > per_stop), key=ticket_allowance,
            )
            selected = (affordable + higher_cost)[:request.travel_days]
            remaining = available - sum(ticket_allowance(item) for item in selected)
            selected_ids = {item.poi_id for item in selected}
            preferred_ids = {spot.poi_id for spots in preferred.values() for spot in spots}
            if remaining < 0 and preferred_ids and not (selected_ids & preferred_ids):
                # 已无法满足预算时，仍保留一个有兴趣匹配的地点并显示实际估算。
                cheapest_preferred = min(
                    (spot for spot in attractions if spot.poi_id in preferred_ids), key=ticket_allowance,
                )
                remaining += ticket_allowance(selected[-1]) - ticket_allowance(cheapest_preferred)
                selected[-1] = cheapest_preferred
                selected_ids = {item.poi_id for item in selected}
            for item in attractions:
                if len(selected) == target_count:
                    break
                cost = ticket_allowance(item)
                if item.poi_id not in selected_ids and cost <= remaining:
                    selected.append(item)
                    remaining -= cost
            attractions = selected

        start_date = date.fromisoformat(request.start_date)
        count = len(attractions)
        days = [
            DayPlan(
                date=(start_date + timedelta(days=index)).isoformat(), day_index=index,
                description=f"第{index + 1}天景点安排", transportation=request.transportation,
                accommodation=request.accommodation,
                attractions=attractions[index * count // request.travel_days:(index + 1) * count // request.travel_days],
            )
            for index in range(request.travel_days)
        ]
        plan = TripPlan(
            city=request.city,
            start_date=request.start_date,
            end_date=request.end_date,
            days=days,
            weather_info=[],
            overall_suggestions="已按所选兴趣和全团预算从高德景点中筛选行程。参考费用请在出发前向景区或商家确认。",
        )
        fill_reference_estimates(plan, request)
        recalculate_trip_budget(plan, request)
        MultiAgentTripPlanner._label_preferences(plan, preferred)
        return plan


# 全局多智能体系统实例
_multi_agent_planner = None


def get_trip_planner_agent() -> MultiAgentTripPlanner:
    """获取多智能体旅行规划系统实例(单例模式)"""
    global _multi_agent_planner

    if _multi_agent_planner is None:
        _multi_agent_planner = MultiAgentTripPlanner()

    return _multi_agent_planner

