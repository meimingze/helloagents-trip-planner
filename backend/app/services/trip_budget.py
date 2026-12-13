"""根据行程单价汇总全团费用。"""

from ..models.schemas import Budget, TripPlan, TripRequest


def recalculate_trip_budget(plan: TripPlan, request: TripRequest | None = None) -> None:
    request = request or plan.planning_request
    if request is None:
        return

    def subtotal(costs: list[int | None], multiplier: int) -> int:
        return sum(cost for cost in costs if cost is not None and cost >= 0) * multiplier

    tickets = [item.ticket_price for day in plan.days for item in day.attractions]
    meals = [item.estimated_cost for day in plan.days for item in day.meals]
    hotels = [day.hotel.estimated_cost if day.hotel else None for day in plan.days[:-1]]
    transit = [
        0 if day.transportation_cost is None and request.transportation == "步行" else day.transportation_cost
        for day in plan.days
    ]
    complete = (
        bool(plan.days)
        and all(day.attractions and day.meals for day in plan.days)
        and all(cost is not None and cost >= 0 for cost in (*tickets, *meals, *hotels, *transit))
    )

    room_count = (request.party_size + 1) // 2
    group_tickets = subtotal(tickets, request.party_size)
    group_meals = subtotal(meals, request.party_size)
    group_hotels = subtotal(hotels, room_count)
    group_transit = subtotal(transit, request.party_size)
    plan.budget = Budget(
        total_attractions=group_tickets,
        total_meals=group_meals,
        total_hotels=group_hotels,
        total_transportation=group_transit,
        total=group_tickets + group_meals + group_hotels + group_transit,
        complete=complete,
    )
