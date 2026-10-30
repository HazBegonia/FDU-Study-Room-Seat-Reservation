from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.audit.schemas import AuditEventOut, AuditEventPage, AuditEventRequest
from app.audit.service import create_event, list_events
from app.identity.models import User
from app.shared.db import get_db
from app.shared.deps import require_permission, require_service_token

router = APIRouter()


@router.post(
    "/internal/v1/audit/events",
    response_model=AuditEventOut,
    status_code=201,
    tags=["internal"],
)
def create_event_endpoint(
    payload: AuditEventRequest,
    db: Session = Depends(get_db),
    _service: str = Depends(require_service_token),
) -> AuditEventOut:
    return AuditEventOut.model_validate(create_event(db, payload))


@router.get(
    "/api/v1/audit/events",
    response_model=AuditEventPage,
    tags=["audit"],
)
def list_events_endpoint(
    actor_id: str | None = None,
    action: str | None = None,
    object_type: str | None = None,
    object_id: str | None = None,
    from_at: datetime | None = Query(default=None, alias="from"),
    to_at: datetime | None = Query(default=None, alias="to"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    user: User = Depends(require_permission("d.audit.read")),
    db: Session = Depends(get_db),
) -> AuditEventPage:
    _ = user
    items, total = list_events(
        db,
        actor_id,
        action,
        object_type,
        object_id,
        from_at,
        to_at,
        page,
        page_size,
    )
    return AuditEventPage(
        items=[AuditEventOut.model_validate(item) for item in items],
        page=page,
        page_size=page_size,
        total=total,
    )
