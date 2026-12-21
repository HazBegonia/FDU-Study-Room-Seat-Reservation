"""Smoke test against the docker compose stack.

Use the local Compose ports or an isolated test deployment's Web proxy.
"""

import os
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import httpx

if os.getenv("CAMPUS_SMOKE") == "test":
    base = "http://web/svc"
    D_URL, M1_URL, M2_URL, M3_URL = (f"{base}/{s}" for s in ("d", "m1", "m2", "m3"))
    PASSWORD = os.environ["D_SEED_ADMIN_PASSWORD"]
    SERVICE_TOKEN = os.environ["M2_TOKEN"]
else:
    D_URL, M1_URL, M2_URL, M3_URL = (f"http://127.0.0.1:{p}" for p in range(8000, 8004))
    PASSWORD = "ChangeMe123!"
    SERVICE_TOKEN = "dev-m2-token"


def fail(message: str) -> None:
    print(f"FAILED: {message}")
    raise SystemExit(1)


def login(username: str) -> str:
    response = httpx.post(
        f"{D_URL}/api/v1/auth/login",
        json={"username": username, "password": PASSWORD},
        timeout=10,
    )
    if response.status_code != 200:
        fail(f"login {username}: HTTP {response.status_code}")
    return response.json()["token"]


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def future_slot(days: int = 2, hour: int = 10) -> tuple[str, str]:
    tz = ZoneInfo("Asia/Shanghai")
    start = (datetime.now(tz) + timedelta(days=days)).replace(
        hour=hour, minute=0, second=0, microsecond=0
    )
    end = start + timedelta(hours=2)
    return (
        start.astimezone(UTC).isoformat().replace("+00:00", "Z"),
        end.astimezone(UTC).isoformat().replace("+00:00", "Z"),
    )


def availability(start: str, end: str) -> dict:
    response = httpx.get(
        f"{M1_URL}/internal/v1/spaces/1/availability",
        headers={"X-Service-Token": SERVICE_TOKEN},
        params={"start_at": start, "end_at": end},
        timeout=10,
    )
    if response.status_code != 200:
        fail(f"availability: {response.text}")
    return response.json()


def main() -> None:
    student = login("student1")
    room_admin = login("roomadmin1")
    admin = login("admin")
    repair = login("repair1")

    users = httpx.get(
        f"{D_URL}/api/v1/users",
        headers=auth(admin),
        params={"page_size": 100},
        timeout=10,
    ).json()["items"]
    repair_id = next(user["id"] for user in users if user["username"] == "repair1")

    start, end = future_slot()
    if availability(start, end)["available"] is not True:
        fail("space should start available")

    application = httpx.post(
        f"{M2_URL}/api/v1/applications",
        headers=auth(student),
        json={
            "space_id": 1,
            "start_at": start,
            "end_at": end,
            "purpose": "compose smoke",
            "expected_people": 10,
        },
        timeout=10,
    )
    if application.status_code != 201:
        fail(f"create application: {application.text}")

    approved = httpx.post(
        f"{M2_URL}/api/v1/applications/{application.json()['id']}/approve",
        headers=auth(room_admin),
        json={"comment": "ok"},
        timeout=10,
    )
    if approved.status_code != 200 or approved.json()["status"] != "APPROVED":
        fail(f"approve: {approved.text}")

    blocked = availability(start, end)
    if blocked["available"] is not False:
        fail("M2 approval did not block the space")
    if [item["source"] for item in blocked["active_restrictions"]] != ["M2_ROOM"]:
        fail("M2 source not recorded")

    student_cancel = httpx.post(
        f"{M2_URL}/api/v1/applications/{application.json()['id']}/cancel",
        headers=auth(student),
        timeout=10,
    )
    if student_cancel.status_code != 403:
        fail("applicant should not cancel an approved application")

    cancelled = httpx.post(
        f"{M2_URL}/api/v1/applications/{application.json()['id']}/cancel",
        headers=auth(room_admin),
        timeout=10,
    )
    if (
        cancelled.status_code != 200
        or availability(start, end)["available"] is not True
    ):
        fail("M2 cancel did not release the space")

    order = httpx.post(
        f"{M3_URL}/api/v1/orders",
        headers=auth(student),
        json={"space_id": 1, "description": "compose smoke repair"},
        timeout=10,
    )
    if order.status_code != 201:
        fail(f"create order: {order.text}")

    assigned = httpx.post(
        f"{M3_URL}/api/v1/orders/{order.json()['id']}/assign",
        headers=auth(admin),
        json={"assignee_id": repair_id},
        timeout=10,
    )
    if assigned.status_code != 200:
        fail(f"assign: {assigned.text}")

    started = httpx.post(
        f"{M3_URL}/api/v1/orders/{order.json()['id']}/start",
        headers=auth(repair),
        timeout=10,
    )
    if started.status_code != 200:
        fail(f"start: {started.text}")
    if availability(start, end)["available"] is not False:
        fail("M3 repair did not block the space")

    completed = httpx.post(
        f"{M3_URL}/api/v1/orders/{order.json()['id']}/complete",
        headers=auth(repair),
        json={"note": "fixed"},
        timeout=10,
    )
    if completed.status_code != 200:
        fail(f"complete: {completed.text}")

    accepted = httpx.post(
        f"{M3_URL}/api/v1/orders/{order.json()['id']}/accept",
        headers=auth(student),
        json={"comment": "ok"},
        timeout=10,
    )
    if accepted.status_code != 200 or availability(start, end)["available"] is not True:
        fail("M3 accept did not restore the space")

    print("compose smoke ok")


if __name__ == "__main__":
    main()
