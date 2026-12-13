"""缺少价格时使用的规划参考金额，单位为元。"""

from dataclasses import dataclass

from ..models.schemas import Attraction, Hotel, Meal, TripPlan, TripRequest


@dataclass(frozen=True)
class ReferenceCosts:
    meals: tuple[int, int, int]
    room: int
    transit: int


def reference_costs(request: TripRequest) -> ReferenceCosts:
    room_count = (request.party_size + 1) // 2
    room_prices = {
        "经济型酒店": (160, 220),
        "舒适型酒店": (240, 320),
        "豪华酒店": (420, 600),
        "民宿": (180, 260),
    }
    transport_prices = {"步行": (0, 0), "自驾": (35, 55), "公共交通": (12, 22), "混合": (22, 35)}
    room = room_prices.get(request.accommodation, (160, 220))
    transit = transport_prices.get(request.transportation, (12, 22))
    standard = ReferenceCosts((15, 32, 33), room[1], transit[1])
    standard_total = (
        request.travel_days * request.party_size * (sum(standard.meals) + standard.transit + 70)
        + (request.travel_days - 1) * room_count * standard.room
    )
    if request.budget_limit is not None and request.budget_limit < standard_total:
        return ReferenceCosts((10, 20, 22), room[0], transit[0])
    return standard


def ticket_allowance(attraction: Attraction) -> int:
    """给类型未知的门票留出金额，具体票价由景区确认。"""
    if attraction.ticket_price is not None and attraction.ticket_price >= 0:
        return attraction.ticket_price
    if any(word in attraction.name for word in ("广场", "街区", "步行街", "夜市", "美食街", "购物中心")):
        return 10
    return 30 if "公园" in attraction.name else 60


def fill_reference_estimates(plan: TripPlan, request: TripRequest) -> None:
    prices = reference_costs(request)
    meal_labels = ("早餐自选", "午餐自选", "晚餐自选")
    meal_types = ("breakfast", "lunch", "dinner")
    meal_prices = dict(zip(meal_types, prices.meals))
    for index, day in enumerate(plan.days):
        for attraction in day.attractions:
            if attraction.ticket_price is None or attraction.ticket_price < 0:
                attraction.ticket_price = ticket_allowance(attraction)
                plan.reference_estimates = True
        if not day.meals:
            day.meals = [Meal(type=kind, name=label, estimated_cost=meal_prices[kind])
                         for kind, label in zip(meal_types, meal_labels)]
            plan.reference_estimates = True
        for meal in day.meals:
            if meal.estimated_cost is None or meal.estimated_cost < 0:
                meal.estimated_cost = meal_prices.get(meal.type, min(prices.meals))
                plan.reference_estimates = True
        if day.transportation_cost is None or day.transportation_cost < 0:
            day.transportation_cost = prices.transit
            plan.reference_estimates = True
        if index < len(plan.days) - 1:
            if day.hotel is None:
                day.hotel = Hotel(name="住宿预算预留", type=request.accommodation)
            if day.hotel.estimated_cost is None or day.hotel.estimated_cost < 0:
                day.hotel.estimated_cost = prices.room
                plan.reference_estimates = True


def restore_missing_historical_estimate(plan: TripPlan) -> bool:
    """修复旧记录把整份未知账单显示为零元的情况。"""
    if plan.planning_request and plan.budget and not plan.budget.complete and plan.budget.total == 0:
        fill_reference_estimates(plan, plan.planning_request)
        return True
    return False
