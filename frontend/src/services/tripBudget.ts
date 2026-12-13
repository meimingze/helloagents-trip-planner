import type { TripPlan } from '@/types'

export function recalculateTripBudget(plan: TripPlan) {
  const request = plan.planning_request
  if (!request) return

  const tickets = plan.days.flatMap(day => day.attractions.map(item => item.ticket_price))
  const meals = plan.days.flatMap(day => day.meals.map(item => item.estimated_cost))
  const hotels = plan.days.slice(0, -1).map(day => day.hotel?.estimated_cost)
  const transit = plan.days.map(day => day.transportation_cost ?? (request.transportation === '步行' ? 0 : undefined))
  const partySize = request.party_size ?? 1
  const subtotal = (costs: (number | null | undefined)[], multiplier: number) =>
    costs.reduce<number>((sum, cost) => sum + Math.max(cost ?? 0, 0), 0) * multiplier

  const total_attractions = subtotal(tickets, partySize)
  const total_meals = subtotal(meals, partySize)
  const total_hotels = subtotal(hotels, Math.ceil(partySize / 2))
  const total_transportation = subtotal(transit, partySize)
  plan.budget = {
    total_attractions, total_meals, total_hotels, total_transportation,
    total: total_attractions + total_meals + total_hotels + total_transportation,
    complete: plan.days.length > 0 && plan.days.every(day => day.attractions.length && day.meals.length) &&
      [...tickets, ...meals, ...hotels, ...transit].every(cost => cost != null && cost >= 0)
  }
}
