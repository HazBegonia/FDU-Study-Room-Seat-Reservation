from datetime import UTC, datetime

from tests.conftest import login


def _event(event_id: str = "event-1", summary: dict | None = None):
    return {
        "event_id": event_id,
        "source": "m1",
        "actor_type": "USER",
        "actor_id": "1",
        "action": "booking.create",
        "object_type": "booking",
        "object_id": "9001",
        "result": "SUCCESS",
        "change_summary": summary or {"seat_id": 101},
        "request_id": "req-1",
        "occurred_at": datetime.now(UTC).isoformat(),
    }


def test_create_and_query_audit_event(client):
    headers = {"X-Service-Token": "dev-d-token"}

    created = client.post("/internal/v1/audit/events", headers=headers, json=_event())
    assert created.status_code == 201

    token = login(client, "admin")
    listing = client.get(
        "/api/v1/audit/events",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert listing.status_code == 200
    assert listing.json()["total"] == 1
    assert listing.json()["items"][0]["action"] == "booking.create"


def test_duplicate_event_is_idempotent_and_conflict_is_rejected(client):
    headers = {"X-Service-Token": "dev-d-token"}

    first = client.post("/internal/v1/audit/events", headers=headers, json=_event())
    second = client.post("/internal/v1/audit/events", headers=headers, json=_event())
    conflict = client.post(
        "/internal/v1/audit/events",
        headers=headers,
        json=_event(summary={"seat_id": 999}),
    )

    assert first.json()["id"] == second.json()["id"]
    assert conflict.status_code == 409
    assert conflict.json()["code"] == "AUDIT_CONFLICT"


def test_sensitive_summary_is_rejected(client):
    response = client.post(
        "/internal/v1/audit/events",
        headers={"X-Service-Token": "dev-d-token"},
        json=_event(summary={"password": "plain-text"}),
    )

    assert response.status_code == 422
    assert response.json()["code"] == "SENSITIVE_FIELD"


def test_student_cannot_query_audit(client):
    token = login(client, "student1")

    response = client.get(
        "/api/v1/audit/events",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403


def test_d_own_change_is_audited(client):
    token = login(client, "admin")
    headers = {"Authorization": f"Bearer {token}"}

    created = client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "username": "audit-user",
            "password": "ChangeMe123!",
            "display_name": "审计测试用户",
        },
    )
    assert created.status_code == 201

    listing = client.get(
        "/api/v1/audit/events",
        headers=headers,
        params={"action": "d.user.create"},
    )

    assert listing.status_code == 200
    assert listing.json()["total"] == 1
    assert listing.json()["items"][0]["object_id"] == str(created.json()["id"])
