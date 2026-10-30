from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit_client import get_audit_client
from app.booking.models import Booking
from app.booking.service import _notify, process_no_shows
from app.notification_client import NotificationClient, get_notification_client
from app.shared.config import get_settings
from app.shared.db import SessionLocal
from app.shared.time import now_utc


def send_due_reminders(
    db: Session,
    client: NotificationClient,
    at: datetime | None = None,
) -> dict[str, int]:
    now = at or now_utc()
    settings = get_settings()
    counts = {"before": 0, "after": 0, "failed": 0}

    before = db.scalars(
        select(Booking).where(
            Booking.status == "PENDING_CHECKIN",
            Booking.reminded_before_at.is_(None),
            Booking.start_at > now,
            Booking.start_at <= now + timedelta(minutes=settings.reminder_before_minutes),
        )
    ).all()
    for booking in before:
        if _notify(
            client,
            booking,
            suffix="before",
            notification_type="BOOKING_REMINDER",
            title="预约即将开始",
            body=f"预约将在 {settings.reminder_before_minutes} 分钟内开始，请准备签到",
        ):
            booking.reminded_before_at = now
            counts["before"] += 1
        else:
            counts["failed"] += 1

    after = db.scalars(
        select(Booking).where(
            Booking.status == "PENDING_CHECKIN",
            Booking.reminded_after_at.is_(None),
            Booking.start_at <= now - timedelta(minutes=settings.reminder_after_minutes),
            Booking.start_at > now - timedelta(minutes=settings.checkin_window_minutes),
        )
    ).all()
    for booking in after:
        if _notify(
            client,
            booking,
            suffix="after",
            notification_type="BOOKING_REMINDER",
            title="签到提醒",
            body="预约已开始，请尽快签到，超时将自动取消",
        ):
            booking.reminded_after_at = now
            counts["after"] += 1
        else:
            counts["failed"] += 1

    db.commit()
    return counts


def run_once() -> dict[str, object]:
    with SessionLocal() as db:
        client = get_notification_client()
        audit = get_audit_client()
        reminders = send_due_reminders(db, client)
        no_shows = process_no_shows(db, client, audit=audit)
    return {"reminders": reminders, "no_shows": no_shows}


def main() -> None:
    print(run_once())


if __name__ == "__main__":
    main()
