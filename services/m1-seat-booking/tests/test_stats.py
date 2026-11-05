from tests.helpers import auth, future_slot


def _book(client, seat_id: int, start: str, end: str, token: str = "student-token"):
    return client.post(
        "/api/v1/bookings",
        headers=auth(token),
        json={"seat_id": seat_id, "start_at": start, "end_at": end},
    )


def _slot(days: int) -> tuple[str, str]:
    start, end = future_slot(days=days)
    return start.isoformat(), end.isoformat()


def test_history_and_rebook_same_seat(client):
    start, end = _slot(days=2)

    assert _book(client, 101, start, end).status_code == 201
    history = client.get("/api/v1/bookings/me", headers=auth("student-token"))
    assert history.status_code == 200
    assert history.json()["total"] == 1

    next_start, next_end = _slot(days=3)
    rebooked = _book(client, 101, next_start, next_end)

    assert rebooked.status_code == 201
    assert rebooked.json()["seat_id"] == 101


def test_seat_stats_groups_by_seat(client):
    start, end = _slot(days=4)

    assert _book(client, 101, start, end).status_code == 201
    assert _book(client, 102, start, end).status_code == 201

    response = client.get(
        "/api/v1/admin/seat-stats",
        headers=auth("room-admin-token"),
        params={"from": start, "to": end},
    )
    forbidden = client.get(
        "/api/v1/admin/seat-stats",
        headers=auth("student-token"),
        params={"from": start, "to": end},
    )

    assert response.status_code == 200
    seats = {item["seat_id"]: item for item in response.json()["seats"]}
    assert seats[101]["bookings"] == 1
    assert seats[102]["bookings"] == 1
    assert seats[101]["utilization"] == 1.0
    assert seats[102]["utilization"] == 1.0
    assert forbidden.status_code == 403


def test_space_utilization_counts_booked_seat_hours(client):
    start, end = _slot(days=5)

    assert _book(client, 101, start, end).status_code == 201

    response = client.get(
        "/api/v1/admin/stats",
        headers=auth("room-admin-token"),
        params={"from": start, "to": end},
    )

    assert response.status_code == 200
    spaces = {item["space_id"]: item for item in response.json()["spaces"]}
    assert spaces[1]["bookings"] == 1
    assert spaces[1]["utilization"] == 0.3333
