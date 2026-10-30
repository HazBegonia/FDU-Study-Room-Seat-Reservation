from datetime import timedelta

from app.booking.models import Booking, SeatRestriction
from app.shared.time import now_utc
from tests.helpers import auth


def _insert_booking(db, start_offset_minutes: int) -> Booking:
    start = now_utc() + timedelta(minutes=start_offset_minutes)
    booking = Booking(
        user_id=1,
        seat_id=101,
        space_id=1,
        start_at=start,
        end_at=start + timedelta(hours=1),
        status="PENDING_CHECKIN",
    )
    db.add(booking)
    db.flush()
    db.add(
        SeatRestriction(
            source="M1_BOOKING",
            source_ref=str(booking.id),
            scope_type="seat",
            scope_id=101,
            start_at=booking.start_at,
            end_at=booking.end_at,
            status="ACTIVE",
        )
    )
    db.commit()
    return booking


def _checkin_code(client) -> str:
    response = client.get(
        "/api/v1/spaces/1/checkin-code",
        headers=auth("room-admin-token"),
    )
    assert response.status_code == 200
    return response.json()["code"]


def test_check_in_success(client, db):
    booking = _insert_booking(db, -5)
    code = _checkin_code(client)

    response = client.post(
        f"/api/v1/bookings/{booking.id}/check-in",
        headers=auth("student-token"),
        json={"code": code},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "CHECKED_IN"


def test_check_in_with_wrong_code(client, db):
    booking = _insert_booking(db, -5)
    _checkin_code(client)

    response = client.post(
        f"/api/v1/bookings/{booking.id}/check-in",
        headers=auth("student-token"),
        json={"code": "000000"},
    )

    assert response.status_code == 422
    assert response.json()["code"] == "INVALID_CHECKIN_CODE"


def test_check_in_after_window(client, db):
    booking = _insert_booking(db, -20)
    code = _checkin_code(client)

    response = client.post(
        f"/api/v1/bookings/{booking.id}/check-in",
        headers=auth("student-token"),
        json={"code": code},
    )

    assert response.status_code == 409
    assert response.json()["code"] == "CHECKIN_EXPIRED"


def test_check_in_before_start(client, db):
    booking = _insert_booking(db, 5)
    code = _checkin_code(client)

    response = client.post(
        f"/api/v1/bookings/{booking.id}/check-in",
        headers=auth("student-token"),
        json={"code": code},
    )

    assert response.status_code == 409
    assert response.json()["code"] == "CHECKIN_NOT_STARTED"
