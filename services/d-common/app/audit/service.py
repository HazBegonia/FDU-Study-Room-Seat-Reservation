from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.audit.models import AuditEvent, utcnow
from app.audit.schemas import AuditEventRequest
from app.shared.errors import ApiError

SENSITIVE_MARKERS = {
    "password",
    "password_hash",
    "token",
    "access_token",
    "refresh_token",
    "secret",
    "credential",
    "credentials",
    "authorization",
}


def _naive(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value
    return value.astimezone(UTC).replace(tzinfo=None)


def _sensitive(value: object) -> bool:
    if isinstance(value, dict):
        for key, item in value.items():
            normalized = str(key).lower()
            if any(marker in normalized for marker in SENSITIVE_MARKERS):
                return True
            if _sensitive(item):
                return True
    elif isinstance(value, list):
        return any(_sensitive(item) for item in value)
    return False


def create_event(db: Session, payload: AuditEventRequest) -> AuditEvent:
    if _sensitive(payload.change_summary):
        raise ApiError(422, "SENSITIVE_FIELD", "变更摘要包含敏感字段")

    existing = db.scalar(
        select(AuditEvent).where(
            AuditEvent.source == payload.source,
            AuditEvent.event_id == payload.event_id,
        )
    )
    if existing is not None:
        if _same_content(existing, payload):
            return existing
        raise ApiError(409, "AUDIT_CONFLICT", "同一事件 ID 已存在不同内容")

    event = AuditEvent(
        event_id=payload.event_id,
        source=payload.source,
        actor_type=payload.actor_type,
        actor_id=payload.actor_id,
        action=payload.action,
        object_type=payload.object_type,
        object_id=payload.object_id,
        result=payload.result,
        change_summary=payload.change_summary,
        request_id=payload.request_id,
        occurred_at=_naive(payload.occurred_at),
        received_at=utcnow(),
    )
    db.add(event)
    try:
        db.commit()
        db.refresh(event)
    except IntegrityError:
        db.rollback()
        existing = db.scalar(
            select(AuditEvent).where(
                AuditEvent.source == payload.source,
                AuditEvent.event_id == payload.event_id,
            )
        )
        if existing is None:
            raise
        if _same_content(existing, payload):
            return existing
        raise ApiError(409, "AUDIT_CONFLICT", "同一事件 ID 已存在不同内容") from None
    return event


def record_event(
    db: Session,
    *,
    source: str,
    actor_type: str,
    actor_id: str,
    action: str,
    object_type: str,
    object_id: str,
    result: str = "SUCCESS",
    change_summary: dict | None = None,
    request_id: str = "",
) -> AuditEvent:
    event = AuditEvent(
        event_id=uuid4().hex,
        source=source,
        actor_type=actor_type,
        actor_id=actor_id,
        action=action,
        object_type=object_type,
        object_id=object_id,
        result=result,
        change_summary=change_summary or {},
        request_id=request_id,
        occurred_at=utcnow(),
        received_at=utcnow(),
    )
    db.add(event)
    return event


def list_events(
    db: Session,
    actor_id: str | None,
    action: str | None,
    object_type: str | None,
    object_id: str | None,
    from_at: datetime | None,
    to_at: datetime | None,
    page: int,
    page_size: int,
) -> tuple[list[AuditEvent], int]:
    stmt = select(AuditEvent)
    if actor_id is not None:
        stmt = stmt.where(AuditEvent.actor_id == actor_id)
    if action is not None:
        stmt = stmt.where(AuditEvent.action == action)
    if object_type is not None:
        stmt = stmt.where(AuditEvent.object_type == object_type)
    if object_id is not None:
        stmt = stmt.where(AuditEvent.object_id == object_id)
    if from_at is not None:
        stmt = stmt.where(AuditEvent.occurred_at >= _naive(from_at))
    if to_at is not None:
        stmt = stmt.where(AuditEvent.occurred_at < _naive(to_at))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = db.scalars(
        stmt.order_by(AuditEvent.occurred_at.desc(), AuditEvent.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return list(items), total


def _same_content(event: AuditEvent, payload: AuditEventRequest) -> bool:
    return (
        event.actor_type == payload.actor_type
        and event.actor_id == payload.actor_id
        and event.action == payload.action
        and event.object_type == payload.object_type
        and event.object_id == payload.object_id
        and event.result == payload.result
        and event.change_summary == payload.change_summary
        and event.request_id == payload.request_id
    )
