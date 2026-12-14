"""覆盖账户权限、行程归属和会话注销。"""

from contextlib import ExitStack
from datetime import date, timedelta
from logging import LogRecord
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from app.api.main import AccessLogPrivacyFilter, app
from app.auth import COOKIE_NAME
from app.config import get_settings
from app.agents.trip_planner_agent import MultiAgentTripPlanner
from app.models.schemas import Attraction, DayPlan, Hotel, Location, Meal, POIInfo, TripPlan, TripRequest
from app.services.amap_service import AmapMCPTool, MCPTool
from app.services.trip_budget import recalculate_trip_budget
from app.services.trip_places import complete_lodging_and_meals
from app.services.trip_privacy import REDACTED
from app.storage import database, trip_values
from create_admin import main as create_admin

PASSWORD = "a-test-password"
WRITE_HEADERS = {"X-Trip-Request": "1"}
TRIP = {
    "city": "杭州", "start_date": "2027-01-02", "end_date": "2027-01-02",
    "travel_days": 1, "transportation": "公共交通", "accommodation": "经济型酒店",
}


class StubPlanner:
    def plan_trip(self, request: TripRequest) -> TripPlan:
        first_day = date.fromisoformat(request.start_date)
        return TripPlan(
            city=request.city, start_date=request.start_date, end_date=request.end_date,
            days=[
                DayPlan(
                    date=(first_day + timedelta(days=index)).isoformat(), day_index=index,
                    description="游览景点", transportation="公共交通", accommodation="经济型酒店",
                    transportation_cost=20, hotel=Hotel(name="测试酒店", estimated_cost=200),
                    attractions=[
                        Attraction(
                            name=name, address="测试地址", location=Location(longitude=120, latitude=30),
                            visit_duration=60, description="测试景点", ticket_price=price,
                        )
                        for name, price in [("景点甲", 40), ("景点乙", 25)]
                    ],
                    meals=[Meal(type="lunch", name="测试午餐", estimated_cost=30)],
                )
                for index in range(request.travel_days)
            ],
            overall_suggestions="出发前查看天气",
        )


class AccountFlowTests(TestCase):
    def setUp(self):
        resources = ExitStack()
        self.addCleanup(resources.close)
        directory = resources.enter_context(TemporaryDirectory())
        resources.enter_context(patch.multiple(
            get_settings(), database_path=Path(directory) / "accounts.sqlite3",
            session_cookie_secure=False, amap_api_key="test",
        ))
        resources.enter_context(patch("app.api.routes.trip.get_trip_planner_agent", return_value=StubPlanner()))
        self.client = resources.enter_context(TestClient(app))
        self.addCleanup(self.client.cookies.clear)

    def test_account_owns_generated_history(self):
        guest = self.client.post("/api/trip/plan", json=TRIP)
        self.assertEqual(guest.status_code, 200)
        self.assertIsNone(guest.json()["history_id"])
        self.assertEqual(self.client.get("/api/history").status_code, 401)

        register = self.client.post(
            "/api/auth/register", json={"username": " 旅客一 ", "password": PASSWORD, "role": "admin"},
            headers=WRITE_HEADERS,
        )
        self.assertEqual(register.status_code, 201, register.text)
        self.assertEqual(register.json()["role"], "user")
        self.assertEqual(register.json()["username"], "旅客一")
        self.assertIn("HttpOnly", register.headers["set-cookie"])
        self.assertEqual(self.client.get("/api/admin/users").status_code, 403)
        self.assertEqual(self.client.get("/api/admin/overview").status_code, 403)
        self.assertEqual(self.client.post("/api/trip/plan", json=TRIP).status_code, 403)

        generated = self.client.post("/api/trip/plan", json=TRIP, headers=WRITE_HEADERS)
        self.assertEqual(generated.status_code, 200, generated.text)
        trip_id = generated.json()["history_id"]
        self.assertEqual(self.client.get("/api/history").json()["items"][0]["id"], trip_id)
        url = f"/api/history/{trip_id}"
        original = self.client.get(url).json()
        edited = {**original, "overall_suggestions": "提前预约"}
        self.assertEqual(self.client.put(url, json=edited, headers=WRITE_HEADERS).status_code, 204)
        self.assertEqual(self.client.get(url).json()["overall_suggestions"], "提前预约")

        with TestClient(app) as other:
            signup = other.post("/api/auth/register", json={"username": "traveler2", "password": PASSWORD}, headers=WRITE_HEADERS)
            self.assertEqual(signup.status_code, 201)
            self.assertEqual(other.get("/api/history").json()["items"], [])
            self.assertEqual(other.get(url).status_code, 404)
            self.assertEqual(other.put(url, json=original, headers=WRITE_HEADERS).status_code, 404)
            self.assertEqual(other.delete(url, headers=WRITE_HEADERS).status_code, 404)

        self.assertEqual(self.client.delete(url).status_code, 403)
        self.assertEqual(self.client.delete(url, headers=WRITE_HEADERS).status_code, 204)
        self.assertEqual(self.client.get(url).status_code, 404)
        token = self.client.cookies.get(COOKIE_NAME)
        self.assertEqual(self.client.post("/api/auth/logout", headers=WRITE_HEADERS).status_code, 204)
        self.client.cookies.set(COOKIE_NAME, token, path="/api")
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

    def test_admin_can_suspend_and_restore_an_account(self):
        with patch("builtins.input", return_value="manager"), patch("create_admin.getpass", return_value=PASSWORD):
            create_admin()
        credentials = {"username": "traveler", "password": PASSWORD}
        traveler = self.client.post("/api/auth/register", json=credentials, headers=WRITE_HEADERS).json()
        self.client.post("/api/trip/plan", json=TRIP, headers=WRITE_HEADERS)
        with TestClient(app) as admin:
            login = admin.post("/api/auth/login", json={"username": "MANAGER", "password": PASSWORD}, headers=WRITE_HEADERS)
            self.assertEqual(login.status_code, 200, login.text)
            self.assertEqual(login.json()["role"], "admin")
            self.assertEqual(len(admin.get("/api/admin/users").json()["items"]), 2)
            self.assertEqual(admin.get("/api/admin/trips").json()["items"][0]["username"], "traveler")
            self.assertEqual(admin.get("/api/history").json()["items"], [])

            url = f"/api/admin/users/{traveler['id']}"
            self.assertEqual(admin.patch(url, json={"is_active": False}, headers=WRITE_HEADERS).status_code, 204)
            self.assertEqual(self.client.get("/api/auth/me").status_code, 401)
            self.assertEqual(self.client.post("/api/auth/login", json=credentials, headers=WRITE_HEADERS).status_code, 403)
            self.assertEqual(admin.patch(url, json={"is_active": True}, headers=WRITE_HEADERS).status_code, 204)
            self.assertEqual(self.client.get("/api/auth/me").status_code, 401)
            self.assertEqual(self.client.post("/api/auth/login", json=credentials, headers=WRITE_HEADERS).status_code, 200)
            self.assertEqual(len(self.client.get("/api/history").json()["items"]), 1)

        with database() as connection:
            stored = connection.execute("SELECT password_hash FROM users WHERE id = ?", (traveler["id"],)).fetchone()
            self.assertNotIn(PASSWORD, stored["password_hash"])

    def test_admin_overview_filters_and_pagination(self):
        with patch("builtins.input", return_value="manager"), patch("create_admin.getpass", return_value=PASSWORD):
            create_admin()
        with database() as connection:
            connection.executemany(
                "INSERT INTO users (username, password_hash, is_active) VALUES (?, 'unused', ?)",
                [(f"旅客{index:02d}", index != 2) for index in range(21)],
            )
            connection.execute("""
                INSERT INTO trips (user_id, city, start_date, end_date, plan_json)
                SELECT id, 'Zürich_湖区', '2027-01-02', '2027-01-03', '{}' FROM users WHERE username = '旅客02'
            """)
            connection.execute("""
                INSERT INTO trips (user_id, city, start_date, end_date, plan_json)
                SELECT id, '杭州', '2027-01-04', '2027-01-04', '{}' FROM users WHERE username = '旅客03'
            """)

        login = self.client.post(
            "/api/auth/login", json={"username": "manager", "password": PASSWORD}, headers=WRITE_HEADERS,
        )
        self.assertEqual(login.status_code, 200)
        overview = self.client.get("/api/admin/overview").json()
        self.assertEqual((overview["total_users"], overview["suspended_users"], overview["total_trips"]), (22, 1, 2))
        self.assertEqual(len(overview["recent_users"]), 5)
        self.assertEqual(overview["recent_trips"][0]["city"], "杭州")
        self.assertNotIn("plan_json", overview["recent_trips"][0])

        first = self.client.get("/api/admin/users", params={"q": "旅客", "role": "user"}).json()
        second = self.client.get("/api/admin/users", params={"q": "旅客", "role": "user", "page": 2}).json()
        self.assertEqual((first["total"], len(first["items"]), first["has_more"]), (21, 20, True))
        self.assertEqual((second["total"], len(second["items"]), second["has_more"]), (21, 1, False))
        self.assertNotIn(second["items"][0]["id"], {user["id"] for user in first["items"]})
        suspended = self.client.get("/api/admin/users", params={"status": "suspended", "role": "user"}).json()
        self.assertEqual([user["username"] for user in suspended["items"]], ["旅客02"])

        found = self.client.get("/api/admin/trips", params={"q": "ZÜRICH_"}).json()
        self.assertEqual([trip["username"] for trip in found["items"]], ["旅客02"])
        self.assertEqual(self.client.get("/api/admin/trips", params={"q": "%"}).json()["total"], 0)
        self.assertEqual(self.client.get("/api/admin/trips", params={"owner": "旅客02"}).json()["total"], 1)
        self.assertEqual(self.client.get("/api/admin/trips", params={"q": "杭州", "owner": "旅客02"}).json()["total"], 0)

    def test_planning_rejects_invalid_dates_and_group_inputs(self):
        invalid = [
            {"end_date": "2027-02-01", "travel_days": 31},
            {"end_date": "2027-02-01", "travel_days": 30},
            {"end_date": "2027-01-05", "travel_days": 3},
            {"end_date": "2027-01-01"}, {"start_date": "2027-02-30"}, {"travel_days": 2},
            {"city": "  "}, {"city": "杭州、苏州"}, {"party_size": 0}, {"party_size": 2.5}, {"budget_limit": -1},
        ]
        for patch_fields in invalid:
            with self.subTest(case=patch_fields):
                self.assertEqual(self.client.post("/api/trip/plan", json={**TRIP, **patch_fields}).status_code, 422)

        accepted = self.client.post("/api/trip/plan", json={**TRIP, "budget_limit": 0, "party_size": 1})
        self.assertEqual(accepted.status_code, 200)
        self.assertEqual(accepted.json()["data"]["budget"]["total_hotels"], 0)
        for end_date, travel_days in [("2027-01-05", 4), ("2027-01-31", 30)]:
            with self.subTest(travel_days=travel_days):
                response = self.client.post(
                    "/api/trip/plan", json={**TRIP, "end_date": end_date, "travel_days": travel_days},
                )
                self.assertEqual(response.status_code, 200)
                self.assertEqual(len(response.json()["data"]["days"]), travel_days)

    def test_group_budget_recalculates_after_edit_and_replanning_keeps_original(self):
        signup = self.client.post(
            "/api/auth/register", json={"username": "group-planner", "password": PASSWORD}, headers=WRITE_HEADERS,
        )
        self.assertEqual(signup.status_code, 201)
        request = {
            **TRIP, "end_date": "2027-01-04", "travel_days": 3, "party_size": 3, "budget_limit": 1835,
            "preferences": ["自然风光"], "free_text_input": "仅用于生成的附加要求",
        }
        first = self.client.post("/api/trip/plan", json=request, headers=WRITE_HEADERS).json()
        self.assertEqual(first["data"]["budget"], {
            "total_attractions": 585, "total_hotels": 800, "total_meals": 270,
            "total_transportation": 180, "total": 1835, "complete": True,
        })
        self.assertEqual(first["data"]["planning_request"]["free_text_input"], "")

        second = self.client.post(
            "/api/trip/plan", json={**request, "budget_limit": 1400, "preferences": ["历史文化"]}, headers=WRITE_HEADERS,
        ).json()
        self.assertNotEqual(first["history_id"], second["history_id"])
        self.assertEqual(second["data"]["planning_request"]["preferences"], ["历史文化"])
        self.assertEqual(second["data"]["planning_request"]["budget_limit"], 1400)

        url = f"/api/history/{first['history_id']}"
        edited = self.client.get(url).json()
        edited["days"][0]["attractions"].pop(1)
        edited["days"][0]["transportation_cost"] = None
        edited["days"][1]["attractions"].reverse()
        edited["planning_request"]["party_size"] = 1
        self.assertEqual(self.client.put(url, json=edited, headers=WRITE_HEADERS).status_code, 204)
        saved = self.client.get(url).json()
        self.assertEqual(saved["planning_request"]["party_size"], 3)
        self.assertEqual(saved["planning_request"]["budget_limit"], 1835)
        self.assertEqual(saved["days"][1]["attractions"][0]["name"], "景点乙")
        self.assertEqual(saved["budget"]["total"], 1700)
        self.assertFalse(saved["budget"]["complete"])

    def test_fallback_uses_city_pois_and_fills_reference_costs(self):
        request = TripRequest(**TRIP)
        with patch("app.services.trip_places.httpx.get") as search:
            search.return_value.json.return_value = {
                "status": "1", "pois": [
                    {"id": "test-1", "name": "西湖", "address": "西湖区", "location": "120.14,30.24"},
                    {"id": "bad", "name": "无效地点", "location": "0,0"},
                ],
            }
            fallback = MultiAgentTripPlanner._create_fallback_plan(request)
        self.assertEqual(search.call_args.kwargs["params"]["region"], "杭州")
        self.assertEqual(len(fallback.days[0].attractions), 1)
        self.assertEqual(fallback.days[0].attractions[0].location.longitude, 120.14)
        self.assertGreater(fallback.days[0].attractions[0].ticket_price, 0)
        self.assertGreater(fallback.budget.total, 0)
        self.assertTrue(fallback.reference_estimates)

    def test_thirty_day_fallback_reads_additional_city_poi_pages(self):
        request = TripRequest(**{**TRIP, "end_date": "2027-01-31", "travel_days": 30})

        def search(_url, *, params, timeout):
            page = params["page_num"]
            response = Mock()
            response.json.return_value = {
                "status": "1",
                "pois": [
                    {"id": f"poi-{page}-{index}", "name": f"景点{index}", "location": "120.14,30.24"}
                    for index in range(params["page_size"])
                ],
            }
            return response

        with patch("app.services.trip_places.httpx.get", side_effect=search) as mocked_search:
            fallback = MultiAgentTripPlanner._create_fallback_plan(request)
        self.assertEqual(len(fallback.days), 30)
        self.assertTrue(all(day.attractions for day in fallback.days))
        self.assertEqual(fallback.days[-1].date, "2027-01-31")
        self.assertEqual([call.kwargs["params"]["page_num"] for call in mocked_search.call_args_list], [1, 2, 3])

    def test_incomplete_model_plan_changes_with_preferences_and_affordability(self):
        def attraction(name):
            return Attraction(
                poi_id=name, name=name, address="测试地点", location=Location(longitude=120, latitude=30),
                visit_duration=60, description="测试景点",
            )

        def lookup(_city, topic):
            if topic == "博物馆":
                return [attraction("历史博物馆"), attraction("地方博物馆")]
            if topic == "风景区":
                return [attraction("山林公园"), attraction("湿地公园")]
            return [attraction("中心广场")]

        planner = MultiAgentTripPlanner.__new__(MultiAgentTripPlanner)
        with patch.object(MultiAgentTripPlanner, "_search_attractions", side_effect=lookup):
            def repair(limit, preferences):
                request = TripRequest(**{**TRIP, "budget_limit": limit, "preferences": preferences})
                incomplete = StubPlanner().plan_trip(request)
                day = incomplete.days[0]
                day.meals = []
                day.transportation_cost = None
                for spot in day.attractions:
                    spot.ticket_price = None
                return planner._apply_preferences_and_budget(incomplete, request)

            history = repair(500, ["历史文化"])
            nature = repair(500, ["自然风光"])
            tight = repair(80, ["历史文化"])

        self.assertEqual(history.days[0].attractions[0].name, "历史博物馆")
        self.assertEqual(nature.days[0].attractions[0].name, "山林公园")
        self.assertEqual([spot.name for spot in tight.days[0].attractions], ["中心广场"])
        self.assertGreater(history.budget.total, tight.budget.total)
        self.assertGreater(tight.budget.total, 0)

    def test_driving_replan_keeps_named_hotel_and_meals_when_matching_interest(self):
        request = TripRequest(**{
            **TRIP, "end_date": "2027-01-03", "travel_days": 2, "transportation": "自驾",
            "party_size": 2, "budget_limit": 2000, "preferences": ["艺术"],
        })
        plan = StubPlanner().plan_trip(request)
        gallery = Attraction(
            poi_id="gallery", name="城市美术馆", address="美术馆地址", location=Location(longitude=120, latitude=30),
            visit_duration=60, description="测试美术馆", ticket_price=45,
        )
        planner = MultiAgentTripPlanner.__new__(MultiAgentTripPlanner)
        with patch.object(MultiAgentTripPlanner, "_search_attractions",
                          side_effect=lambda _city, keyword: [gallery] if keyword else plan.days[0].attractions):
            revised = planner._apply_preferences_and_budget(plan, request)
        self.assertEqual(revised.days[0].transportation, "自驾")
        self.assertEqual(revised.days[0].hotel.name, "测试酒店")
        self.assertIn("测试午餐", [meal.name for meal in revised.days[0].meals])
        matched = [spot for day in revised.days for spot in day.attractions if spot.poi_id == "gallery"]
        self.assertEqual(matched[0].matched_preferences, ["艺术"])

    def test_custom_requirements_reach_poi_search_and_survive_budget_and_meal_repairs(self):
        requirements = "一定要去良渚博物院，午餐只吃素食"
        request = TripRequest(**{**TRIP, "budget_limit": 80, "free_text_input": requirements})
        model_plan = StubPlanner().plan_trip(request)
        day = model_plan.days[0]
        day.attractions[0].name = "良渚博物院"
        day.meals[0].name = "素食餐厅"
        planner = MultiAgentTripPlanner.__new__(MultiAgentTripPlanner)
        planner.llm = Mock()
        planner.llm.invoke.return_value = model_plan.model_dump_json()
        weather_agent = Mock()
        weather_agent.run.side_effect = RuntimeError("天气服务不可用")
        hotel_agent = Mock()
        hotel_agent.run.return_value = "无住宿需求"
        attraction_agent = Mock()
        attraction_agent.run.return_value = "良渚博物院，杭州余杭"

        with patch.object(planner, "_new_map_agent", side_effect=[attraction_agent, weather_agent, hotel_agent]), \
             patch.object(planner, "_create_fallback_plan") as fallback, \
             patch("app.services.trip_places.search_city_pois", return_value=[]):
            plan = planner.plan_trip(request)

        self.assertIn(requirements, attraction_agent.run.call_args.args[0])
        prompt = planner.llm.invoke.call_args.args[0][-1]["content"]
        self.assertIn(requirements, prompt)
        self.assertIn("良渚博物院，杭州余杭", prompt)
        fallback.assert_not_called()
        self.assertEqual(plan.days[0].attractions[0].name, "良渚博物院")
        self.assertEqual(next(meal.name for meal in plan.days[0].meals if meal.type == "lunch"), "素食餐厅")
        self.assertGreater(plan.budget.total, request.budget_limit)

    def test_custom_requirements_fallback_tells_user_they_were_not_applied(self):
        request = TripRequest(**{**TRIP, "free_text_input": "私人行程要求"})
        planner = MultiAgentTripPlanner.__new__(MultiAgentTripPlanner)
        with patch.object(planner, "_new_map_agent", side_effect=RuntimeError), \
             patch.object(planner, "_create_fallback_plan", return_value=StubPlanner().plan_trip(request)), \
             patch("app.agents.trip_planner_agent.complete_lodging_and_meals"):
            plan = planner.plan_trip(request)

        self.assertIn("未能生成包含「其他要求」的行程", plan.overall_suggestions)
        self.assertNotIn(request.free_text_input, plan.overall_suggestions)

    def test_model_context_is_isolated_and_filters_personal_information(self):
        phone, email, identity = "138 0013 8000", "demo@example.com", "11010519491231002X"
        first = TripRequest(**{
            **TRIP, "free_text_input": f"姓名：示例小明，住址：示例街1号，{phone}，{email}，{identity}，希望少走路",
        })
        second = TripRequest(**{**TRIP, "city": "成都"})
        planner = MultiAgentTripPlanner.__new__(MultiAgentTripPlanner)
        planner.amap_tool = Mock()
        planner.amap_tool.get_expanded_tools.return_value = []
        planner.llm = Mock()
        planner.llm.invoke.side_effect = [
            "景点资料", "天气资料", "住宿资料", StubPlanner().plan_trip(first).model_dump_json(),
            "景点资料", "天气资料", "住宿资料", StubPlanner().plan_trip(second).model_dump_json(),
        ]
        with patch("app.services.trip_places.search_city_pois", return_value=[]):
            planner.plan_trip(first)
            planner.plan_trip(second)

        calls = [call.args[0] for call in planner.llm.invoke.call_args_list]
        self.assertEqual(len(calls), 8)
        first_context = str(calls[:4])
        self.assertIn("希望少走路", first_context)
        self.assertIn(REDACTED, first_context)
        for private_value in (phone, email, identity, "示例小明", "示例街1号"):
            self.assertNotIn(private_value, first_context)
        self.assertNotIn("杭州", str(calls[4:]))
        self.assertNotIn("希望少走路", str(calls[4:]))

    def test_map_tool_filters_nested_outbound_arguments(self):
        tool = AmapMCPTool.__new__(AmapMCPTool)
        with patch.object(MCPTool, "run", return_value="景区电话：010-12345678") as outbound:
            result = tool.run({
                "tool_name": "maps_text_search",
                "arguments": {"keywords": "博物馆 demo@example.com", "city": "杭州"},
            })
        self.assertEqual(outbound.call_args.args[0]["arguments"], {
            "keywords": f"博物馆 {REDACTED}", "city": "杭州",
        })
        self.assertNotIn("010-12345678", result)

    def test_generated_and_edited_history_filters_personal_information(self):
        self.client.post("/api/auth/register", json={"username": "privacy-test", "password": PASSWORD}, headers=WRITE_HEADERS)
        private_value = "demo@example.com"
        model_plan = StubPlanner().plan_trip(TripRequest(**TRIP))
        model_plan.overall_suggestions = f"联系人：示例姓名，邮箱 {private_value}，建议少走路"
        with patch("app.api.routes.trip.get_trip_planner_agent", return_value=Mock(plan_trip=Mock(return_value=model_plan))):
            response = self.client.post("/api/trip/plan", json={**TRIP, "free_text_input": private_value}, headers=WRITE_HEADERS)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertNotIn(private_value, response.text)
        self.assertIn("建议少走路", response.json()["data"]["overall_suggestions"])
        result = response.json()
        trip_id = result["history_id"]
        result["data"]["days"][0]["description"] = "手机 13800138000，参观博物馆"
        edit = self.client.put(f"/api/history/{trip_id}", json=result["data"], headers=WRITE_HEADERS)
        self.assertEqual(edit.status_code, 204)
        with database() as connection:
            stored = connection.execute("SELECT plan_json FROM trips WHERE id = ?", (trip_id,)).fetchone()[0]
        self.assertNotIn(private_value, stored)
        self.assertNotIn("示例姓名", stored)
        self.assertNotIn("13800138000", stored)
        self.assertIn("参观博物馆", stored)

    def test_signed_in_user_can_generate_without_saving_to_history(self):
        self.client.post("/api/auth/register", json={"username": "temporary-trip", "password": PASSWORD}, headers=WRITE_HEADERS)
        response = self.client.post("/api/trip/plan?save_to_history=false", json=TRIP, headers=WRITE_HEADERS)
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.json()["history_id"])
        self.assertTrue(response.json()["data"]["days"])
        self.assertEqual(self.client.get("/api/history").json()["items"], [])

    def test_validation_error_omits_private_field_input(self):
        private_value = "demo@example.com"
        response = self.client.post("/api/trip/plan", json={**TRIP, "party_size": private_value})
        self.assertEqual(response.status_code, 422)
        self.assertNotIn(private_value, response.text)
        self.assertEqual(response.json()["detail"][0]["loc"], ["body", "party_size"])

    def test_private_data_is_excluded_from_error_and_access_logs(self):
        private_value = "demo@example.com"
        planner = Mock()
        planner.plan_trip.side_effect = RuntimeError(private_value)
        with patch("app.api.routes.trip.get_trip_planner_agent", return_value=planner), \
             self.assertLogs("app.api.routes.trip", level="ERROR") as logs:
            response = self.client.post("/api/trip/plan", json=TRIP)
        self.assertEqual(response.status_code, 500)
        self.assertNotIn(private_value, response.text)
        self.assertNotIn(private_value, "\n".join(logs.output))

        access = LogRecord(
            "uvicorn.access", 20, "", 0, '%s - "%s %s HTTP/%s" %d',
            ("127.0.0.1:1234", "GET", f"/api/poi/search?keywords={private_value}", "1.1", 200), None,
        )
        self.assertTrue(AccessLogPrivacyFilter().filter(access))
        self.assertIn("GET /api/poi/search HTTP/1.1", access.getMessage())
        self.assertNotIn(private_value, access.getMessage())

    def test_driving_plan_fills_missing_night_and_meals_from_city_pois(self):
        request = TripRequest(**{
            **TRIP, "end_date": "2027-01-03", "travel_days": 2, "transportation": "自驾",
            "preferences": ["美食"],
        })
        plan = StubPlanner().plan_trip(request)
        for day in plan.days:
            day.hotel = None
            day.meals = []

        def lookup(city, keyword=None, *, types, near=None):
            self.assertEqual(city, request.city)
            if keyword is None:
                keyword = "经济型酒店" if types == "100000" else "地方菜"
            names = {
                "经济型酒店": ["景区酒店"], "早餐": ["早餐店"],
                "地方菜": ["景区咖啡", "本地餐厅甲", "本地餐厅乙"],
            }[keyword]
            return [
                POIInfo(id=name, name=name, type=types, address="测试地址",
                        location=Location(longitude=120, latitude=30))
                for name in names
            ]

        with patch("app.services.trip_places.search_city_pois", side_effect=lookup):
            complete_lodging_and_meals(plan, request)
        self.assertEqual(plan.days[0].hotel.name, "景区酒店")
        self.assertIsNone(plan.days[1].hotel)
        self.assertEqual([meal.name for meal in plan.days[0].meals], ["早餐店", "本地餐厅甲", "本地餐厅乙"])
        self.assertEqual(plan.days[0].meals[1].address, "测试地址")
        self.assertEqual(plan.days[0].meals[1].poi_id, "本地餐厅甲")

    def test_saves_concrete_recommendations_in_place_for_existing_trip(self):
        self.client.post(
            "/api/auth/register", json={"username": "recommendation-owner", "password": PASSWORD}, headers=WRITE_HEADERS,
        )
        response = self.client.post(
            "/api/trip/plan", json={**TRIP, "end_date": "2027-01-03", "travel_days": 2},
            headers=WRITE_HEADERS,
        )
        self.assertEqual(response.status_code, 200)
        saved = response.json()
        trip_id = saved["history_id"]
        url = f"/api/history/{trip_id}/recommendations"
        self.assertEqual(self.client.post(url).status_code, 403)

        def lookup(_city, keyword=None, *, types, near=None):
            if types == "100000":
                entries = [("hotel-id", "景区酒店")]
            elif keyword == "早餐":
                entries = [("breakfast-id", "早餐铺")]
            else:
                entries = [("lunch-id", "午餐餐厅"), ("dinner-id", "晚餐餐厅")]
            return [
                POIInfo(id=identifier, name=name, type=types, address="测试地址",
                        location=near or Location(longitude=120, latitude=30))
                for identifier, name in entries
            ]

        with patch("app.services.trip_places.search_city_pois", side_effect=lookup) as search:
            result = self.client.post(url, headers=WRITE_HEADERS)
            self.assertEqual(result.status_code, 200, result.text)
            self.assertTrue(any(call.kwargs.get("near") for call in search.call_args_list))
            self.assertEqual(result.json()["days"][0]["hotel"]["poi_id"], "hotel-id")
            observed_calls = search.call_count
            self.assertEqual(self.client.post(url, headers=WRITE_HEADERS).status_code, 200)
            self.assertEqual(search.call_count, observed_calls)

        updated = self.client.get(f"/api/history/{trip_id}").json()
        self.assertEqual(updated["days"][0]["attractions"], saved["data"]["days"][0]["attractions"])
        self.assertEqual(updated["days"][0]["meals"][0]["poi_id"], "breakfast-id")
        self.assertEqual(updated["days"][0]["meals"][2]["address"], "测试地址")
        self.assertEqual(len(self.client.get("/api/history").json()["items"]), 1)
        with TestClient(app) as guest:
            self.assertEqual(guest.post(url, headers=WRITE_HEADERS).status_code, 401)

    def test_old_zero_budget_loads_a_reference_estimate_without_replacing_spots(self):
        user = self.client.post(
            "/api/auth/register", json={"username": "old-plan", "password": PASSWORD}, headers=WRITE_HEADERS,
        ).json()
        request = TripRequest(**{**TRIP, "party_size": 2, "budget_limit": 300})
        broken = StubPlanner().plan_trip(request)
        broken.planning_request = request
        day = broken.days[0]
        day.meals = []
        day.transportation_cost = None
        for spot in day.attractions:
            spot.ticket_price = None
        recalculate_trip_budget(broken)
        self.assertEqual(broken.budget.total, 0)
        with database() as connection:
            trip_id = connection.execute("""
                INSERT INTO trips (user_id, city, start_date, end_date, plan_json) VALUES (?, ?, ?, ?, ?)
            """, (user["id"], *trip_values(broken))).lastrowid
        recovered = self.client.get(f"/api/history/{trip_id}").json()
        self.assertTrue(recovered["reference_estimates"])
        self.assertGreater(recovered["budget"]["total"], 0)
        self.assertEqual([spot["name"] for spot in recovered["days"][0]["attractions"]], ["景点甲", "景点乙"])
