from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.audit_client import AuditClient, get_audit_client
from app.d_client import DClient, get_d_client
from app.m1_client import M1Client, get_m1_client
from app.notification_client import NotificationClient, get_notification_client
from app.order.schemas import (
    AcceptRequest,
    AssignRequest,
    CompleteRequest,
    CreateOrderRequest,
    OrderOut,
    OrderPage,
    RateRequest,
    RatingOut,
)
from app.order.service import (
    accept_order,
    assign_order,
    cancel_order,
    complete_order,
    create_order,
    get_order,
    list_all_orders,
    list_my_orders,
    rate_order,
    start_order,
)
from app.shared.db import get_db
from app.shared.deps import UserContext, get_current_user, require_permission

router = APIRouter()


@router.post("/api/v1/orders", response_model=OrderOut, status_code=201, tags=["orders"])
def create_order_endpoint(
    payload: CreateOrderRequest,
    user: UserContext = Depends(require_permission("m3.order.create")),
    d_client: DClient = Depends(get_d_client),
    audit: AuditClient = Depends(get_audit_client),
    db: Session = Depends(get_db),
) -> OrderOut:
    return OrderOut.model_validate(create_order(db, user, d_client, payload, audit))


@router.get("/api/v1/orders/me", response_model=OrderPage, tags=["orders"])
def list_my_orders_endpoint(
    status: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    user: UserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderPage:
    items, total = list_my_orders(db, user, status, page, page_size)
    return OrderPage(
        items=[OrderOut.model_validate(item) for item in items],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get("/api/v1/orders", response_model=OrderPage, tags=["orders"])
def list_all_orders_endpoint(
    status: str | None = None,
    assignee_id: int | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _user: UserContext = Depends(require_permission("m3.order.read_all")),
    db: Session = Depends(get_db),
) -> OrderPage:
    items, total = list_all_orders(db, status, assignee_id, page, page_size)
    return OrderPage(
        items=[OrderOut.model_validate(item) for item in items],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get("/api/v1/orders/{order_id}", response_model=OrderOut, tags=["orders"])
def get_order_endpoint(
    order_id: int,
    user: UserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderOut:
    return OrderOut.model_validate(get_order(db, user, order_id))


@router.post("/api/v1/orders/{order_id}/assign", response_model=OrderOut, tags=["orders"])
def assign_order_endpoint(
    order_id: int,
    payload: AssignRequest,
    user: UserContext = Depends(require_permission("m3.order.assign")),
    notification: NotificationClient = Depends(get_notification_client),
    audit: AuditClient = Depends(get_audit_client),
    db: Session = Depends(get_db),
) -> OrderOut:
    return OrderOut.model_validate(
        assign_order(db, user, order_id, payload.assignee_id, notification, audit)
    )


@router.post("/api/v1/orders/{order_id}/start", response_model=OrderOut, tags=["orders"])
def start_order_endpoint(
    order_id: int,
    user: UserContext = Depends(require_permission("m3.order.process")),
    m1_client: M1Client = Depends(get_m1_client),
    audit: AuditClient = Depends(get_audit_client),
    db: Session = Depends(get_db),
) -> OrderOut:
    return OrderOut.model_validate(start_order(db, user, m1_client, order_id, audit))


@router.post("/api/v1/orders/{order_id}/complete", response_model=OrderOut, tags=["orders"])
def complete_order_endpoint(
    order_id: int,
    payload: CompleteRequest,
    user: UserContext = Depends(require_permission("m3.order.process")),
    notification: NotificationClient = Depends(get_notification_client),
    audit: AuditClient = Depends(get_audit_client),
    db: Session = Depends(get_db),
) -> OrderOut:
    return OrderOut.model_validate(
        complete_order(db, user, order_id, payload.note, notification, audit)
    )


@router.post("/api/v1/orders/{order_id}/accept", response_model=OrderOut, tags=["orders"])
def accept_order_endpoint(
    order_id: int,
    payload: AcceptRequest,
    user: UserContext = Depends(get_current_user),
    m1_client: M1Client = Depends(get_m1_client),
    notification: NotificationClient = Depends(get_notification_client),
    audit: AuditClient = Depends(get_audit_client),
    db: Session = Depends(get_db),
) -> OrderOut:
    return OrderOut.model_validate(
        accept_order(db, user, m1_client, order_id, payload.comment, notification, audit)
    )


@router.post("/api/v1/orders/{order_id}/rate", response_model=RatingOut, tags=["orders"])
def rate_order_endpoint(
    order_id: int,
    payload: RateRequest,
    user: UserContext = Depends(get_current_user),
    audit: AuditClient = Depends(get_audit_client),
    db: Session = Depends(get_db),
) -> RatingOut:
    return RatingOut.model_validate(
        rate_order(db, user, order_id, payload.score, payload.comment, audit)
    )


@router.post("/api/v1/orders/{order_id}/cancel", response_model=OrderOut, tags=["orders"])
def cancel_order_endpoint(
    order_id: int,
    user: UserContext = Depends(get_current_user),
    m1_client: M1Client = Depends(get_m1_client),
    notification: NotificationClient = Depends(get_notification_client),
    audit: AuditClient = Depends(get_audit_client),
    db: Session = Depends(get_db),
) -> OrderOut:
    return OrderOut.model_validate(
        cancel_order(db, user, m1_client, order_id, notification, audit)
    )
