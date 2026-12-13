"""覆盖账户权限、行程归属和会话注销。"""

from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.api.main import app
from app.auth import COOKIE_NAME
from app.config import get_settings
from app.models.schemas import TripPlan, TripRequest
from app.storage import database
from create_admin import main as create_admin

PASSWORD = "a-test-password"
WRITE_HEADERS = {"X-Trip-Request": "1"}
TRIP = {
    "city": "杭州", "start_date": "2027-01-02", "end_date": "2027-01-02",
    "travel_days": 1, "transportation": "公共交通", "accommodation": "经济型酒店",
}


class StubPlanner:
    def plan_trip(self, request: TripRequest) -> TripPlan:
        return TripPlan(
            city=request.city, start_date=request.start_date, end_date=request.end_date,
            days=[], overall_suggestions="出发前查看天气",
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
