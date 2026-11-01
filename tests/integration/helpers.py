from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import httpx

from stack import Stack

SERVICE_TOKEN = "dev-m2-token"


def login(stack: Stack, username: str, password: str = "ChangeMe123!") -> str:
    response = httpx.post(
        f"{stack.d_url}/api/v1/auth/login",
        json={"username": username, "password": password},
        timeout=10,
    )
    assert response.status_code == 200, response.text
    return response.json()["token"]


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def user_id(stack: Stack, admin_token: str, username: str) -> int:
    response = httpx.get(
        f"{stack.d_url}/api/v1/users",
        headers=auth(admin_token),
        params={"page_size": 100},
        timeout=10,
    )
    assert response.status_code == 200, response.text
    for user in response.json()["items"]:
        if user["username"] == username:
            return int(user["id"])
    raise AssertionError(f"user not found: {username}")


def future_slot(days: int = 1, hour: int = 10, duration: int = 2) -> tuple[str, str]:
    timezone_info = ZoneInfo("Asia/Shanghai")
    start = (datetime.now(timezone_info) + timedelta(days=days)).replace(
        hour=hour,
        minute=0,
        second=0,
        microsecond=0,
    )
    end = start + timedelta(hours=duration)
    return (
        start.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
        end.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
    )


def availability(stack: Stack, space_id: int, start: str, end: str) -> dict:
    response = httpx.get(
        f"{stack.m1_url}/internal/v1/spaces/{space_id}/availability",
        headers={"X-Service-Token": SERVICE_TOKEN},
        params={"start_at": start, "end_at": end},
        timeout=10,
    )
    assert response.status_code == 200, response.text
    return response.json()


def seat_state(stack: Stack, seat_id: int, space_id: int) -> dict:
    response = httpx.get(
        f"{stack.m1_url}/internal/v1/seats/{seat_id}/state",
        headers={"X-Service-Token": SERVICE_TOKEN},
        params={"space_id": space_id},
        timeout=10,
    )
    assert response.status_code == 200, response.text
    return response.json()


def create_application(
    stack: Stack,
    token: str,
    space_id: int,
    start: str,
    end: str,
) -> dict:
    response = httpx.post(
        f"{stack.m2_url}/api/v1/applications",
        headers=auth(token),
        json={
            "space_id": space_id,
            "start_at": start,
            "end_at": end,
            "purpose": "集成测试",
            "expected_people": 20,
        },
        timeout=10,
    )
    assert response.status_code == 201, response.text
    return response.json()


def decide_application(
    stack: Stack,
    token: str,
    application_id: int,
    decision: str,
) -> httpx.Response:
    return httpx.post(
        f"{stack.m2_url}/api/v1/applications/{application_id}/{decision}",
        headers=auth(token),
        json={"comment": decision},
        timeout=10,
    )


def cancel_application(stack: Stack, token: str, application_id: int) -> httpx.Response:
    return httpx.post(
        f"{stack.m2_url}/api/v1/applications/{application_id}/cancel",
        headers=auth(token),
        timeout=10,
    )


def create_order(stack: Stack, token: str, space_id: int, description: str) -> dict:
    response = httpx.post(
        f"{stack.m3_url}/api/v1/orders",
        headers=auth(token),
        json={
            "space_id": space_id,
            "description": description,
            "priority": "NORMAL",
        },
        timeout=10,
    )
    assert response.status_code == 201, response.text
    return response.json()


def order_action(
    stack: Stack,
    token: str,
    order_id: int,
    action: str,
    body: dict | None = None,
) -> httpx.Response:
    return httpx.post(
        f"{stack.m3_url}/api/v1/orders/{order_id}/{action}",
        headers=auth(token),
        json=body or {},
        timeout=10,
    )
