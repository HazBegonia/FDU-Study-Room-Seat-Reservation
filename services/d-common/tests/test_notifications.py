from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.identity.models import User
from app.notification.models import Notification
from app.notification.service import process_pending
from tests.conftest import login


class FakeSender:
    channel = "console"

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.calls: list[tuple[str, str, str]] = []

    def send(self, recipient: str, subject: str, body: str) -> None:
        if self.fail:
            raise RuntimeError("channel down")
        self.calls.append((recipient, subject, body))


def _payload(recipient_id: int, event_id: str = "event-1", title: str = "提醒"):
    return {
        "event_id": event_id,
        "source": "m1",
        "recipient_id": recipient_id,
        "type": "BOOKING_REMINDER",
        "object_type": "booking",
        "object_id": "9001",
        "content": {"title": title, "body": "预约即将开始"},
    }


def _student_id(db) -> int:
    user = db.scalar(select(User).where(User.username == "student1"))
    assert user is not None
    return user.id


def test_create_and_read_notification(client, db):
    token = login(client, "student1")
    student_id = _student_id(db)

    created = client.post(
        "/internal/v1/notifications",
        headers={"X-Service-Token": "dev-d-token"},
        json=_payload(student_id),
    )

    assert created.status_code == 201
    assert created.json()["status"] == "PENDING"

    notification_id = created.json()["id"]
    read = client.get(
        f"/api/v1/notifications/{notification_id}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert read.status_code == 200
    assert read.json()["recipient_id"] == student_id


def test_duplicate_event_is_idempotent_and_conflict_is_rejected(client, db):
    student_id = _student_id(db)
    headers = {"X-Service-Token": "dev-d-token"}

    first = client.post("/internal/v1/notifications", headers=headers, json=_payload(student_id))
    second = client.post("/internal/v1/notifications", headers=headers, json=_payload(student_id))
    conflict = client.post(
        "/internal/v1/notifications",
        headers=headers,
        json=_payload(student_id, title="不同内容"),
    )

    assert first.json()["id"] == second.json()["id"]
    assert conflict.status_code == 409
    assert conflict.json()["code"] == "NOTIFICATION_CONFLICT"


def test_other_user_cannot_read_notification(client, db):
    student_id = _student_id(db)
    created = client.post(
        "/internal/v1/notifications",
        headers={"X-Service-Token": "dev-d-token"},
        json=_payload(student_id),
    )
    token = login(client, "repair1")

    response = client.get(
        f"/api/v1/notifications/{created.json()['id']}",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403


def test_process_pending_marks_accepted(db):
    student_id = _student_id(db)
    notification = Notification(
        event_id="event-accept",
        source="m1",
        recipient_id=student_id,
        type="BOOKING_REMINDER",
        content={"title": "提醒", "body": "内容"},
        status="PENDING",
        attempts=0,
    )
    db.add(notification)
    db.commit()
    sender = FakeSender()

    result = process_pending(db, sender)

    db.refresh(notification)
    assert result["accepted"] == 1
    assert notification.status == "ACCEPTED"
    assert len(sender.calls) == 1


def test_process_pending_retries_then_fails(db):
    student_id = _student_id(db)
    notification = Notification(
        event_id="event-fail",
        source="m1",
        recipient_id=student_id,
        type="BOOKING_REMINDER",
        content={"title": "提醒", "body": "内容"},
        status="PENDING",
        attempts=0,
    )
    db.add(notification)
    db.commit()

    sender = FakeSender(fail=True)
    assert process_pending(db, sender)["retrying"] == 1
    assert process_pending(db, sender)["retrying"] == 1
    result = process_pending(db, sender)

    db.refresh(notification)
    assert result["failed"] == 1
    assert notification.status == "FAILED"
    assert notification.attempts == 3


def test_expired_notification_is_not_delivered(db):
    student_id = _student_id(db)
    notification = Notification(
        event_id="event-expired",
        source="m1",
        recipient_id=student_id,
        type="BOOKING_REMINDER",
        content={"title": "提醒", "body": "内容"},
        status="PENDING",
        attempts=0,
        expires_at=datetime.now(UTC).replace(tzinfo=None) - timedelta(minutes=1),
    )
    db.add(notification)
    db.commit()
    sender = FakeSender()

    result = process_pending(db, sender)

    db.refresh(notification)
    assert result["expired"] == 1
    assert notification.status == "EXPIRED"
    assert sender.calls == []
