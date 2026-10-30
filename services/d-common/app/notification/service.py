from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.identity.models import User
from app.identity.service import permissions_for_user
from app.notification.models import Notification, NotificationAttempt, utcnow
from app.notification.schemas import NotificationRequest
from app.notification.sender import NotificationSender
from app.shared.config import get_settings
from app.shared.errors import ApiError


def _naive(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value
    return value.astimezone(UTC).replace(tzinfo=None)


def create_notification(db: Session, payload: NotificationRequest) -> Notification:
    existing = db.scalar(
        select(Notification).where(
            Notification.source == payload.source,
            Notification.event_id == payload.event_id,
        )
    )
    if existing is not None:
        if _same_content(existing, payload):
            return existing
        raise ApiError(409, "NOTIFICATION_CONFLICT", "同一事件已存在不同内容")

    notification = Notification(
        event_id=payload.event_id,
        source=payload.source,
        recipient_id=payload.recipient_id,
        recipient_address=payload.recipient_address,
        type=payload.type,
        object_type=payload.object_type,
        object_id=payload.object_id,
        content=payload.content,
        status="PENDING",
        attempts=0,
        expires_at=_naive(payload.expires_at),
    )
    db.add(notification)
    try:
        db.commit()
        db.refresh(notification)
    except IntegrityError:
        db.rollback()
        existing = db.scalar(
            select(Notification).where(
                Notification.source == payload.source,
                Notification.event_id == payload.event_id,
            )
        )
        if existing is None:
            raise
        if _same_content(existing, payload):
            return existing
        raise ApiError(409, "NOTIFICATION_CONFLICT", "同一事件已存在不同内容") from None
    return notification


def process_pending(
    db: Session,
    sender: NotificationSender,
    limit: int = 100,
) -> dict[str, int]:
    settings = get_settings()
    now = utcnow()
    notifications = db.scalars(
        select(Notification)
        .where(Notification.status.in_(["PENDING", "RETRYING"]))
        .order_by(Notification.id)
        .limit(limit)
    ).all()
    counts = {"accepted": 0, "retrying": 0, "failed": 0, "expired": 0}
    for notification in notifications:
        if notification.expires_at is not None and notification.expires_at <= now:
            notification.status = "EXPIRED"
            counts["expired"] += 1
            db.commit()
            continue

        notification.attempts += 1
        recipient = (
            notification.recipient_address
            or f"user-{notification.recipient_id}@example.invalid"
        )
        subject = str(notification.content.get("title") or notification.type)
        body = str(notification.content.get("body") or "")
        try:
            sender.send(recipient, subject, body)
        except Exception as exc:  # noqa: BLE001
            notification.last_error = str(exc)[:255]
            failed = notification.attempts >= settings.notification_max_attempts
            notification.status = "FAILED" if failed else "RETRYING"
            counts["failed" if failed else "retrying"] += 1
            db.add(
                NotificationAttempt(
                    notification_id=notification.id,
                    attempt_no=notification.attempts,
                    channel=sender.channel,
                    status="FAILED",
                    error=str(exc)[:255],
                )
            )
        else:
            notification.status = "ACCEPTED"
            counts["accepted"] += 1
            db.add(
                NotificationAttempt(
                    notification_id=notification.id,
                    attempt_no=notification.attempts,
                    channel=sender.channel,
                    status="ACCEPTED",
                )
            )
        db.commit()
    return counts


def get_notification(db: Session, user: User, notification_id: int) -> Notification:
    notification = db.get(Notification, notification_id)
    if notification is None:
        raise ApiError(404, "NOTIFICATION_NOT_FOUND", "通知不存在")
    if (
        notification.recipient_id != user.id
        and "d.notification.read" not in permissions_for_user(db, user.id)
    ):
        raise ApiError(403, "FORBIDDEN", "无权查看该通知")
    return notification


def list_my_notifications(
    db: Session,
    user: User,
    status: str | None,
    page: int,
    page_size: int,
) -> tuple[list[Notification], int]:
    stmt = select(Notification).where(Notification.recipient_id == user.id)
    if status is not None:
        stmt = stmt.where(Notification.status == status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = db.scalars(
        stmt.order_by(Notification.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return list(items), total


def _same_content(notification: Notification, payload: NotificationRequest) -> bool:
    return (
        notification.recipient_id == payload.recipient_id
        and notification.recipient_address == payload.recipient_address
        and notification.type == payload.type
        and notification.content == payload.content
    )
