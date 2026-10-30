from datetime import datetime, timedelta

from sqlalchemy import func, select

from app.booking.jobs import send_due_reminders
from app.booking.models import Booking, SeatRestriction, Violation
from app.booking.service import process_no_shows
from app.shared.time import now_utc


class FakeNotificationClient:
    def __init__(self) -> None:
        self.sent: list[dict] = []

    def send(self, payload: dict) -> dict:
        self.sent.append(payload)
        return {"id": len(self.sent)}


def _insert_booking(db, start: datetime, with_restriction: bool = False) -> Booking:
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
    if with_restriction:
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


def test_before_reminder_is_sent_once(db):
    booking = _insert_booking(db, now_utc() + timedelta(minutes=14))
    client = FakeNotificationClient()

    first = send_due_reminders(db, client)
    second = send_due_reminders(db, client)

    db.refresh(booking)
    assert first["before"] == 1
    assert second["before"] == 0
    assert booking.reminded_before_at is not None
    assert client.sent[0]["event_id"] == f"booking-{booking.id}-before"


def test_after_start_reminder_is_sent(db):
    booking = _insert_booking(db, now_utc() - timedelta(minutes=10))
    client = FakeNotificationClient()

    result = send_due_reminders(db, client)

    db.refresh(booking)
    assert result["after"] == 1
    assert booking.reminded_after_at is not None
    assert client.sent[0]["event_id"] == f"booking-{booking.id}-after"


def test_no_show_creates_violation_and_releases_restriction(db):
    start = now_utc() - timedelta(minutes=30)
    booking = _insert_booking(db, start, with_restriction=True)
    restriction = db.scalar(select(SeatRestriction))

    processed = process_no_shows(db)

    db.refresh(booking)
    db.refresh(restriction)
    assert processed == 1
    assert booking.status == "NO_SHOW"
    assert restriction.status == "RELEASED"
    assert db.scalar(select(func.count()).select_from(Violation)) == 1


def test_no_show_sends_notification(db):
    start = now_utc() - timedelta(minutes=30)
    booking = _insert_booking(db, start)
    client = FakeNotificationClient()

    process_no_shows(db, client)

    assert client.sent[0]["event_id"] == f"booking-{booking.id}-no-show"
    assert client.sent[0]["type"] == "BOOKING_NO_SHOW"


def test_no_show_is_idempotent(db):
    _insert_booking(db, now_utc() - timedelta(minutes=30))

    assert process_no_shows(db) == 1
    assert process_no_shows(db) == 0
