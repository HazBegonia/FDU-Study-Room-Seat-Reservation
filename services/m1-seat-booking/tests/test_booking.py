from datetime import timedelta

from tests.helpers import auth, future_slot


def test_student_only_sees_own_department_and_public_spaces(client):
    own = client.get("/api/v1/spaces", headers=auth("student-token"))
    other = client.get("/api/v1/spaces", headers=auth("other-token"))

    assert own.status_code == 200
    assert {item["code"] for item in own.json()["items"]} == {"LIB-3F-01", "CS-101"}
    assert [item["code"] for item in other.json()["items"]] == ["LIB-3F-01"]


def test_room_admin_sees_spaces_from_all_departments(client):
    response = client.get("/api/v1/spaces", headers=auth("other-admin-token"))

    assert response.status_code == 200
    assert {item["code"] for item in response.json()["items"]} == {
        "LIB-3F-01",
        "CS-101",
    }


def test_list_bookable_seats_and_socket_filter(client):
    start, end = future_slot()
    params = {"start_at": start.isoformat(), "end_at": end.isoformat()}

    all_seats = client.get(
        "/api/v1/spaces/1/seats",
        params=params,
        headers=auth("student-token"),
    )
    rail_seats = client.get(
        "/api/v1/spaces/1/seats",
        params={**params, "socket_type": "rail"},
        headers=auth("student-token"),
    )
    ordinary_seats = client.get(
        "/api/v1/spaces/1/seats",
        params={**params, "socket_type": "ordinary"},
        headers=auth("student-token"),
    )

    assert all_seats.status_code == 200
    assert all_seats.json()["total"] == 3
    assert rail_seats.json()["total"] == 1
    assert rail_seats.json()["items"][0]["code"] == "A-02"
    assert [item["code"] for item in ordinary_seats.json()["items"]] == ["A-03"]


def test_create_booking_then_conflict(client):
    start, end = future_slot()
    payload = {
        "seat_id": 101,
        "start_at": start.isoformat(),
        "end_at": end.isoformat(),
    }

    created = client.post("/api/v1/bookings", json=payload, headers=auth("student-token"))
    conflict = client.post("/api/v1/bookings", json=payload, headers=auth("student-token"))

    assert created.status_code == 201
    assert created.json()["status"] == "PENDING_CHECKIN"
    assert conflict.status_code == 409
    assert conflict.json()["code"] == "BOOKING_CONFLICT"


def test_duration_limit(client):
    start, _ = future_slot()
    end = start + timedelta(hours=5)

    response = client.post(
        "/api/v1/bookings",
        json={
            "seat_id": 101,
            "start_at": start.isoformat(),
            "end_at": end.isoformat(),
        },
        headers=auth("student-token"),
    )

    assert response.status_code == 422
    assert response.json()["code"] == "DURATION_EXCEEDED"


def test_non_hour_booking_is_rejected(client):
    start, end = future_slot()
    start = start + timedelta(minutes=30)

    response = client.post(
        "/api/v1/bookings",
        json={
            "seat_id": 101,
            "start_at": start.isoformat(),
            "end_at": end.isoformat(),
        },
        headers=auth("student-token"),
    )

    assert response.status_code == 422
    assert response.json()["code"] == "INVALID_TIME_RANGE"


def test_department_mismatch_is_rejected(client):
    start, end = future_slot()

    response = client.post(
        "/api/v1/bookings",
        json={
            "seat_id": 201,
            "start_at": start.isoformat(),
            "end_at": end.isoformat(),
        },
        headers=auth("other-token"),
    )

    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"


def test_cancel_releases_the_seat(client):
    start, end = future_slot()
    params = {"start_at": start.isoformat(), "end_at": end.isoformat()}
    booking = client.post(
        "/api/v1/bookings",
        json={"seat_id": 101, **params},
        headers=auth("student-token"),
    ).json()

    during = client.get(
        "/api/v1/spaces/1/seats",
        params=params,
        headers=auth("student-token"),
    )
    cancelled = client.post(
        f"/api/v1/bookings/{booking['id']}/cancel",
        headers=auth("student-token"),
    )
    after = client.get(
        "/api/v1/spaces/1/seats",
        params=params,
        headers=auth("student-token"),
    )

    assert during.json()["total"] == 2
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"
    assert after.json()["total"] == 3


def test_availability_reports_existing_bookings(client):
    start, end = future_slot()
    params = {"start_at": start.isoformat(), "end_at": end.isoformat()}
    created = client.post(
        "/api/v1/bookings",
        json={"seat_id": 101, **params},
        headers=auth("student-token"),
    )
    assert created.status_code == 201

    availability = client.get(
        "/internal/v1/spaces/1/availability",
        params=params,
        headers={"X-Service-Token": "dev-m2-token"},
    )

    assert availability.status_code == 200
    assert availability.json()["available"] is False
    assert len(availability.json()["active_bookings"]) == 1


def test_create_booking_emits_audit(client, fake_audit):
    start, end = future_slot()

    client.post(
        "/api/v1/bookings",
        json={
            "seat_id": 101,
            "start_at": start.isoformat(),
            "end_at": end.isoformat(),
        },
        headers=auth("student-token"),
    )

    assert any(event["action"] == "m1.booking.create" for event in fake_audit.events)


def test_other_student_cannot_read_booking(client):
    start, end = future_slot()
    booking = client.post(
        "/api/v1/bookings",
        json={
            "seat_id": 101,
            "start_at": start.isoformat(),
            "end_at": end.isoformat(),
        },
        headers=auth("student-token"),
    ).json()

    response = client.get(
        f"/api/v1/bookings/{booking['id']}",
        headers=auth("other-token"),
    )

    assert response.status_code == 403
