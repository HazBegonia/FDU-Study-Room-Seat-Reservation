from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.identity.models import User
from app.notification.schemas import NotificationOut, NotificationPage, NotificationRequest
from app.notification.service import (
    create_notification,
    get_notification,
    list_my_notifications,
)
from app.shared.db import get_db
from app.shared.deps import get_current_user, require_service_token

router = APIRouter()


@router.post(
    "/internal/v1/notifications",
    response_model=NotificationOut,
    status_code=201,
    tags=["internal"],
)
def create_notification_endpoint(
    payload: NotificationRequest,
    db: Session = Depends(get_db),
    _service: str = Depends(require_service_token),
) -> NotificationOut:
    return NotificationOut.model_validate(create_notification(db, payload))


@router.get(
    "/api/v1/notifications/{notification_id}",
    response_model=NotificationOut,
    tags=["notifications"],
)
def get_notification_endpoint(
    notification_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationOut:
    return NotificationOut.model_validate(get_notification(db, user, notification_id))


@router.get(
    "/api/v1/me/notifications",
    response_model=NotificationPage,
    tags=["notifications"],
)
def list_my_notifications_endpoint(
    status: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationPage:
    items, total = list_my_notifications(db, user, status, page, page_size)
    return NotificationPage(
        items=[NotificationOut.model_validate(item) for item in items],
        page=page,
        page_size=page_size,
        total=total,
    )
