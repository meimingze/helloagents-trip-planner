"""高德地点检索，以及行程缺少餐饮和住宿时的具体建议。"""

from concurrent.futures import ThreadPoolExecutor

import httpx

from ..config import get_settings
from ..models.schemas import Hotel, Location, Meal, POIInfo, TripPlan, TripRequest
from .trip_privacy import redact_personal_data

POI_PAGE_SIZE = 25
MAX_DINING_AREAS = 4
MEAL_LABELS = {"breakfast": "早餐", "lunch": "午餐", "dinner": "晚餐"}
MEAL_PLACEHOLDERS = {f"{label}{suffix}" for label in MEAL_LABELS.values() for suffix in ("自选", "推荐", "待确认")}
RESTAURANT_TYPES = "050100|050200|050300"
SNACK_ONLY = ("咖啡", "奶茶", "冷饮", "甜品", "茶艺", "酒吧", "糕饼")


def search_city_pois(city: str, keyword: str | None = None, *,
                     types: str | None = None, page: int = 1, near: Location | None = None) -> list[POIInfo]:
    params = {
        "key": get_settings().amap_api_key, "region": redact_personal_data(city), "city_limit": "true",
        "page_size": POI_PAGE_SIZE, "page_num": page,
    }
    if keyword:
        params["keywords"] = redact_personal_data(keyword)
    if types:
        params["types"] = types
    endpoint = "text"
    if near:
        endpoint = "around"
        params.update({
            "location": f"{near.longitude:.6f},{near.latitude:.6f}",
            "radius": 3000,
            "sortrule": "distance",
        })
    try:
        response = httpx.get(f"https://restapi.amap.com/v5/place/{endpoint}", params=params, timeout=6)
        response.raise_for_status()
        data = response.json()
        if data.get("status") != "1" or not isinstance(data.get("pois"), list):
            return []
    except (httpx.HTTPError, ValueError, AttributeError):
        return []

    places = {}
    for raw in data["pois"]:
        if not isinstance(raw, dict) or not isinstance(raw.get("name"), str) or not isinstance(raw.get("id"), str):
            continue
        if not raw["name"].strip() or not raw["id"].strip():
            continue
        try:
            lon, lat = map(float, str(raw.get("location", "")).split(","))
            if (lon, lat) == (0, 0) or not (-180 <= lon <= 180 and -90 <= lat <= 90):
                continue
            places.setdefault(raw["id"], POIInfo(
                id=raw["id"], name=raw["name"], address=raw.get("address") or city,
                location=Location(longitude=lon, latitude=lat), type=raw.get("type") or "",
            ))
        except (TypeError, ValueError):
            continue
    return list(places.values())


def has_hotel(hotel: Hotel | None) -> bool:
    return bool(hotel and hotel.name.strip() and hotel.name.strip() not in {
        "住宿预算预留", "住宿自选", "酒店预算预留", "酒店名称", "待定",
    })


def has_meal(meal: Meal | None) -> bool:
    if not meal:
        return False
    name = meal.name.strip()
    return bool(name and name not in MEAL_PLACEHOLDERS | {"待定"} and
                not any(name.endswith(f"周边{label}") for label in MEAL_LABELS.values()) and
                (meal.type not in ("lunch", "dinner") or not any(word in name for word in SNACK_ONLY)))


def is_concrete_meal(meal: Meal | None) -> bool:
    return bool(has_meal(meal) and meal and (meal.poi_id or (meal.address and meal.location)))


def is_concrete_hotel(hotel: Hotel | None) -> bool:
    return bool(has_hotel(hotel) and hotel and (hotel.poi_id or (hotel.address and hotel.location)))


def missing_recommendations(plan: TripPlan) -> bool:
    return (
        any(not is_concrete_hotel(day.hotel) for day in plan.days[:-1])
        or any(not any(meal.type == kind and is_concrete_meal(meal) for meal in day.meals)
               for day in plan.days for kind in MEAL_LABELS)
    )


def preserve_recommendations(original: TripPlan, replacement: TripPlan) -> None:
    for source, target in zip(original.days, replacement.days):
        if has_hotel(source.hotel):
            target.hotel = source.hotel.model_copy(deep=True)
        named_meals = [meal.model_copy(deep=True) for meal in source.meals if has_meal(meal)]
        known_types = {meal.type for meal in named_meals}
        target.meals = named_meals + [meal for meal in target.meals if meal.type not in known_types]


def complete_lodging_and_meals(plan: TripPlan, request: TripRequest, *, preserve_named: bool = False) -> int:
    """从实际地点补齐缺失的建议，保留原有具体酒店及餐厅。"""
    keep_hotel = has_hotel if preserve_named else is_concrete_hotel
    keep_meal = has_meal if preserve_named else is_concrete_meal
    nights = plan.days[:-1]
    missing_hotel = any(not keep_hotel(day.hotel) for day in nights)
    missing_days = [
        day for day in plan.days
        if any(not any(meal.type == kind and keep_meal(meal) for meal in day.meals) for kind in MEAL_LABELS)
    ]
    missing_meals = {kind for day in missing_days for kind in MEAL_LABELS
                     if not any(meal.type == kind and keep_meal(meal) for meal in day.meals)}
    if not missing_hotel and not missing_meals:
        return 0

    def distance(place: POIInfo, anchor: Location) -> float:
        return (place.location.longitude - anchor.longitude) ** 2 + (place.location.latitude - anchor.latitude) ** 2

    anchors = {}
    for day in missing_days:
        if not day.attractions:
            continue
        for attraction in (day.attractions[0], day.attractions[len(day.attractions) // 2], day.attractions[-1]):
            point = attraction.location
            anchors.setdefault((round(point.longitude, 2), round(point.latitude, 2)), point)
    areas = list(anchors.values())
    sample_count = min(MAX_DINING_AREAS, len(areas))
    sampled_areas = [areas[index * len(areas) // sample_count] for index in range(sample_count)]
    hotel_anchor = next((day.attractions[-1].location for day in nights if day.attractions), None)

    with ThreadPoolExecutor(max_workers=4) as pool:
        hotel_job = pool.submit(search_city_pois, request.city, request.accommodation, types="100000") if missing_hotel else None
        nearby_hotel_job = (
            pool.submit(search_city_pois, request.city, types="100000", near=hotel_anchor)
            if missing_hotel and hotel_anchor else None
        )
        breakfast_jobs = [
            pool.submit(search_city_pois, request.city, "早餐", types="050000", near=point)
            for point in sampled_areas
        ] if "breakfast" in missing_meals else []
        food_jobs = [pool.submit(search_city_pois, request.city, types=RESTAURANT_TYPES, near=point) for point in sampled_areas]
        food_keyword = "地方菜" if "美食" in request.preferences else None
        city_food_job = pool.submit(search_city_pois, request.city, food_keyword, types=RESTAURANT_TYPES) if missing_meals else None

        nearby_hotels = nearby_hotel_job.result() if nearby_hotel_job else []
        hotels = hotel_job.result() if hotel_job else []
        breakfast = {place.id: place for job in breakfast_jobs for place in job.result()}
        if "breakfast" in missing_meals and not breakfast:
            breakfast = {place.id: place for place in search_city_pois(request.city, "早餐", types="050000")}
        restaurants = {place.id: place for job in food_jobs for place in job.result()}
        local_cuisine_ids = set()
        if city_food_job:
            city_restaurants = city_food_job.result()
            if food_keyword:
                local_cuisine_ids = {place.id for place in city_restaurants}
            if food_keyword and not city_restaurants:
                city_restaurants = search_city_pois(request.city, types=RESTAURANT_TYPES)
            for place in city_restaurants:
                restaurants.setdefault(place.id, place)

    added = 0
    all_restaurants = [place for place in restaurants.values()
                       if not any(word in f"{place.name} {place.type}" for word in SNACK_ONLY)]
    breakfast_places = list(breakfast.values())
    lodging_choices = hotels + nearby_hotels
    if lodging_choices:
        lodging = min(lodging_choices, key=lambda item: distance(item, hotel_anchor)) if hotel_anchor else lodging_choices[0]
        for day in nights:
            if not keep_hotel(day.hotel):
                day.hotel = Hotel(name=lodging.name, address=lodging.address, location=lodging.location,
                                  poi_id=lodging.id, type=lodging.type or request.accommodation)
                added += 1

    for day in missing_days:
        existing = {meal.type: meal for meal in day.meals if meal.type in MEAL_LABELS}
        used = {meal.name for meal in existing.values() if keep_meal(meal)}
        meals = []
        for kind, label in MEAL_LABELS.items():
            current = existing.get(kind)
            if keep_meal(current):
                meals.append(current)
                continue
            meal_index = {"breakfast": 0, "lunch": (len(day.attractions) - 1) // 2, "dinner": -1}[kind]
            nearby = day.attractions[meal_index] if day.attractions else None
            places = all_restaurants
            if kind == "breakfast" and breakfast_places:
                close_breakfast = [
                    place for place in breakfast_places
                    if not nearby or distance(place, nearby.location) <= 0.035**2
                ]
                places = close_breakfast or all_restaurants or breakfast_places
            elif kind != "breakfast" and nearby and local_cuisine_ids:
                local_choices = [
                    place for place in all_restaurants
                    if place.id in local_cuisine_ids and place.name not in used and distance(place, nearby.location) <= 0.035**2
                ]
                places = local_choices or all_restaurants
            available = [place for place in places if place.name not in used]
            choices = available or places
            place = min(choices, key=lambda item: distance(item, nearby.location)) if nearby and choices else next(iter(choices), None)
            if place:
                used.add(place.name)
                meals.append(Meal(type=kind, name=place.name, address=place.address, location=place.location,
                                  poi_id=place.id))
                added += 1
            elif has_meal(current):
                meals.append(current)
            else:
                meals.append(Meal(type=kind, name=f"{label}待确认", estimated_cost=current.estimated_cost if current else None,
                                  description="地图服务暂未返回具体餐厅。"))
        day.meals = meals + [meal for meal in day.meals if meal.type not in MEAL_LABELS]
    return added
