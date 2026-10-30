from tests.helpers import future_slot


def _payload(start, end, source: str = "M2_ROOM", ref: str = "app-1"):
    return {
        "source": source,
        "source_ref": ref,
        "scope_type": "space",
        "scope_id": 1,
        "start_at": start.isoformat(),
        "end_at": end.isoformat(),
    }


def test_restriction_lifecycle(client):
    start, end = future_slot()
    headers = {"X-Service-Token": "dev-m2-token"}

    first = client.post(
        "/internal/v1/restrictions",
        headers=headers,
        json=_payload(start, end),
    )
    second = client.post(
        "/internal/v1/restrictions",
        headers=headers,
        json=_payload(start, end),
    )

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["id"] == second.json()["id"]

    state = client.get(
        "/internal/v1/seats/101/state",
        params={"space_id": 1},
        headers=headers,
    )
    assert state.status_code == 200
    assert state.json()["bookable"] is False
    assert state.json()["restrictions"][0]["source"] == "M2_ROOM"

    blocked = client.get(
        "/internal/v1/spaces/1/availability",
        params={"start_at": start.isoformat(), "end_at": end.isoformat()},
        headers=headers,
    )
    assert blocked.json()["available"] is False

    released = client.delete(
        "/internal/v1/restrictions/M2_ROOM/app-1",
        headers=headers,
    )
    assert released.status_code == 204

    available = client.get(
        "/internal/v1/spaces/1/availability",
        params={"start_at": start.isoformat(), "end_at": end.isoformat()},
        headers=headers,
    )
    assert available.json()["available"] is True


def test_internal_endpoints_require_service_token(client):
    response = client.get("/internal/v1/seats/101/state")

    assert response.status_code == 401
    assert response.json()["code"] == "SERVICE_UNAUTHORIZED"


def test_m2_restriction_requires_time_range(client):
    response = client.post(
        "/internal/v1/restrictions",
        headers={"X-Service-Token": "dev-m2-token"},
        json={
            "source": "M2_ROOM",
            "source_ref": "app-2",
            "scope_type": "space",
            "scope_id": 1,
        },
    )

    assert response.status_code == 422
    assert response.json()["code"] == "INVALID_TIME_RANGE"
