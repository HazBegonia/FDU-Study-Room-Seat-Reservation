from datetime import timedelta

from sqlalchemy import func, select

from app.booking.models import Booking, SeatRestriction, Violation
from app.booking.service import process_no_shows
from app.shared.time import now_utc


def test_no_show_creates_violation_and_releases_restriction(db):
    start = now_utc() - timedelta(minutes=30)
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
    restriction = SeatRestriction(
        source="M1_BOOKING",
        source_ref=str(booking.id),
        scope_type="seat",
        scope_id=101,
        start_at=booking.start_at,
        end_at=booking.end_at,
        status="ACTIVE",
    )
    db.add(restriction)
    db.commit()

    processed = process_no_shows(db)

    db.refresh(booking)
    db.refresh(restriction)
    assert processed == 1
    assert booking.status == "NO_SHOW"
    assert restriction.status == "RELEASED"
    assert db.scalar(select(func.count()).select_from(Violation)) == 1


def test_no_show_is_idempotent(db):
    start = now_utc() - timedelta(minutes=30)
    booking = Booking(
        user_id=1,
        seat_id=101,
        space_id=1,
        start_at=start,
        end_at=start + timedelta(hours=1),
        status="PENDING_CHECKIN",
    )
    db.add(booking)
    db.commit()

    assert process_no_shows(db) == 1
    assert process_no_shows(db) == 0
