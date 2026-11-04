from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.audit_client import AuditClient
from app.d_client import DClient
from app.m1_client import M1Client
from app.notification_client import NotificationClient
from app.order.models import RepairEvent, RepairOrder, RepairRating, utcnow
from app.order.schemas import CreateOrderRequest
from app.shared.config import get_settings
from app.shared.deps import UserContext
from app.shared.errors import ApiError
from app.shared.time import now_utc

TERMINAL_STATUSES = {"ACCEPTED", "RATED", "CANCELLED"}
ESCALATION_PREFIX = "超时未处理:"


def _query():
    return select(RepairOrder).options(
        selectinload(RepairOrder.events),
        selectinload(RepairOrder.rating),
    )


def _get_order(db: Session, order_id: int) -> RepairOrder:
    order = db.scalar(_query().where(RepairOrder.id == order_id))
    if order is None:
        raise ApiError(404, "ORDER_NOT_FOUND", "工单不存在")
    return order


def get_order(db: Session, user: UserContext, order_id: int) -> RepairOrder:
    order = _get_order(db, order_id)
    if order.reporter_id == user.user_id or order.assignee_id == user.user_id:
        return order
    if "m3.order.read_all" in user.permissions or "super_admin" in user.roles:
        return order
    raise ApiError(403, "FORBIDDEN", "无权查看该工单")


def create_order(
    db: Session,
    user: UserContext,
    d_client: DClient,
    payload: CreateOrderRequest,
    audit: AuditClient | None = None,
) -> RepairOrder:
    d_client.get_space(user.token, payload.space_id)
    order = RepairOrder(
        reporter_id=user.user_id,
        space_id=payload.space_id,
        seat_id=payload.seat_id,
        description=payload.description,
        priority=payload.priority,
        status="REPORTED",
    )
    db.add(order)
    db.flush()
    _add_event(db, order, "CREATED", user.user_id)
    db.commit()
    db.refresh(order)
    _emit_audit(
        audit,
        "USER",
        str(user.user_id),
        "m3.order.create",
        order.id,
        {"space_id": order.space_id, "seat_id": order.seat_id},
    )
    return order


def list_my_orders(
    db: Session,
    user: UserContext,
    status: str | None,
    page: int,
    page_size: int,
) -> tuple[list[RepairOrder], int]:
    stmt = _query().where(RepairOrder.reporter_id == user.user_id)
    if status is not None:
        stmt = stmt.where(RepairOrder.status == status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = db.scalars(
        stmt.order_by(RepairOrder.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return list(items), total


def list_all_orders(
    db: Session,
    status: str | None,
    assignee_id: int | None,
    page: int,
    page_size: int,
) -> tuple[list[RepairOrder], int]:
    stmt = _query()
    if status is not None:
        stmt = stmt.where(RepairOrder.status == status)
    if assignee_id is not None:
        stmt = stmt.where(RepairOrder.assignee_id == assignee_id)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = db.scalars(
        stmt.order_by(RepairOrder.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return list(items), total


def assign_order(
    db: Session,
    user: UserContext,
    order_id: int,
    assignee_id: int,
    notification: NotificationClient | None = None,
    audit: AuditClient | None = None,
) -> RepairOrder:
    order = _get_order(db, order_id)
    if order.status != "REPORTED":
        raise ApiError(409, "INVALID_STATE", "只有待派单工单可以派单")
    order.assignee_id = assignee_id
    order.status = "ASSIGNED"
    order.assigned_at = utcnow()
    _add_event(db, order, "ASSIGNED", user.user_id)
    db.commit()
    db.refresh(order)
    _notify(
        notification,
        f"repair-{order.id}-assigned",
        assignee_id,
        "REPAIR_UPDATE",
        order.id,
        "新的维修工单",
        f"工单 {order.id} 已派给你",
    )
    _emit_audit(
        audit,
        "USER",
        str(user.user_id),
        "m3.order.assign",
        order.id,
        {"assignee_id": assignee_id},
    )
    return order


def start_order(
    db: Session,
    user: UserContext,
    m1_client: M1Client,
    order_id: int,
    audit: AuditClient | None = None,
) -> RepairOrder:
    order = _get_order(db, order_id)
    if order.status != "ASSIGNED":
        raise ApiError(409, "INVALID_STATE", "只有已派单工单可以开始维修")
    if order.assignee_id != user.user_id:
        raise ApiError(403, "FORBIDDEN", "只有被派单的维修人员可以开始维修")
    bookings = m1_client.active_bookings(order.space_id)
    if bookings:
        raise ApiError(
            409,
            "SPACE_HAS_BOOKINGS",
            "该空间存在未完成的个人预约，请先处理",
            {"booking_ids": [booking["id"] for booking in bookings]},
        )
    m1_client.create_restriction(
        {
            "source": "M3_REPAIR",
            "source_ref": str(order.id),
            "scope_type": "space",
            "scope_id": order.space_id,
            "start_at": None,
            "end_at": None,
        },
        idempotency_key=f"m3-{order.id}-start",
    )
    order.status = "IN_PROGRESS"
    order.started_at = utcnow()
    _add_event(db, order, "STARTED", user.user_id)
    db.commit()
    db.refresh(order)
    _emit_audit(
        audit,
        "USER",
        str(user.user_id),
        "m3.order.start",
        order.id,
        {"space_id": order.space_id},
    )
    return order


def complete_order(
    db: Session,
    user: UserContext,
    order_id: int,
    note: str | None,
    notification: NotificationClient | None = None,
    audit: AuditClient | None = None,
) -> RepairOrder:
    order = _get_order(db, order_id)
    if order.status != "IN_PROGRESS":
        raise ApiError(409, "INVALID_STATE", "只有维修中工单可以提交完工")
    if order.assignee_id != user.user_id:
        raise ApiError(403, "FORBIDDEN", "只有被派单的维修人员可以提交完工")
    order.status = "COMPLETED"
    order.completed_at = utcnow()
    _add_event(db, order, "COMPLETED", user.user_id, note)
    db.commit()
    db.refresh(order)
    _notify(
        notification,
        f"repair-{order.id}-completed",
        order.reporter_id,
        "REPAIR_UPDATE",
        order.id,
        "工单已完工",
        f"工单 {order.id} 已提交完工，请验收",
    )
    _emit_audit(
        audit,
        "USER",
        str(user.user_id),
        "m3.order.complete",
        order.id,
    )
    return order


def accept_order(
    db: Session,
    user: UserContext,
    m1_client: M1Client,
    order_id: int,
    comment: str | None,
    notification: NotificationClient | None = None,
    audit: AuditClient | None = None,
) -> RepairOrder:
    order = _get_order(db, order_id)
    if order.status != "COMPLETED":
        raise ApiError(409, "INVALID_STATE", "只有已完工工单可以验收")
    if (
        order.reporter_id != user.user_id
        and "m3.order.accept_all" not in user.permissions
        and "super_admin" not in user.roles
    ):
        raise ApiError(403, "FORBIDDEN", "只有上报人或管理员可以验收")
    m1_client.release_restriction("M3_REPAIR", str(order.id))
    order.status = "ACCEPTED"
    order.accepted_at = utcnow()
    _add_event(db, order, "ACCEPTED", user.user_id, comment)
    db.commit()
    db.refresh(order)
    _notify(
        notification,
        f"repair-{order.id}-accepted",
        order.reporter_id,
        "REPAIR_UPDATE",
        order.id,
        "工单已验收",
        f"工单 {order.id} 已验收通过",
    )
    _emit_audit(
        audit,
        "USER",
        str(user.user_id),
        "m3.order.accept",
        order.id,
    )
    return order


def rate_order(
    db: Session,
    user: UserContext,
    order_id: int,
    score: int,
    comment: str | None,
    audit: AuditClient | None = None,
) -> RepairRating:
    order = _get_order(db, order_id)
    if order.reporter_id != user.user_id:
        raise ApiError(403, "FORBIDDEN", "只有上报人可以评价")
    if order.rating is not None:
        raise ApiError(409, "ALREADY_RATED", "该工单已评价")
    if order.status != "ACCEPTED":
        raise ApiError(409, "INVALID_STATE", "只有已验收工单可以评价")
    rating = RepairRating(order_id=order.id, score=score, comment=comment)
    db.add(rating)
    order.status = "RATED"
    _add_event(db, order, "RATED", user.user_id)
    db.commit()
    db.refresh(rating)
    _emit_audit(
        audit,
        "USER",
        str(user.user_id),
        "m3.order.rate",
        order.id,
        {"score": score},
    )
    return rating


def cancel_order(
    db: Session,
    user: UserContext,
    m1_client: M1Client,
    order_id: int,
    notification: NotificationClient | None = None,
    audit: AuditClient | None = None,
) -> RepairOrder:
    order = _get_order(db, order_id)
    is_reporter = order.reporter_id == user.user_id
    is_admin = "super_admin" in user.roles
    if not is_reporter and not is_admin:
        raise ApiError(403, "FORBIDDEN", "无权取消该工单")
    if not is_admin and order.status != "REPORTED":
        raise ApiError(409, "INVALID_STATE", "只有待派单工单可以由上报人取消")
    if order.status in TERMINAL_STATUSES:
        raise ApiError(409, "INVALID_STATE", "当前状态不能取消")
    if order.status == "IN_PROGRESS":
        m1_client.release_restriction("M3_REPAIR", str(order.id))
    order.status = "CANCELLED"
    order.cancelled_at = utcnow()
    _add_event(db, order, "CANCELLED", user.user_id)
    db.commit()
    db.refresh(order)
    _notify(
        notification,
        f"repair-{order.id}-cancelled",
        order.reporter_id,
        "REPAIR_UPDATE",
        order.id,
        "工单已取消",
        f"工单 {order.id} 已取消",
    )
    _emit_audit(
        audit,
        "USER",
        str(user.user_id),
        "m3.order.cancel",
        order.id,
    )
    return order


def process_escalations(
    db: Session,
    at: datetime | None = None,
    notification: NotificationClient | None = None,
    d_client: DClient | None = None,
) -> int:
    now = at or now_utc()
    admin_ids: list[int] = []
    if d_client is not None:
        try:
            admin_ids = [
                int(user["id"])
                for user in d_client.list_users_by_role("super_admin")
            ]
        except ApiError:
            admin_ids = []
    settings = get_settings()
    assign_cutoff = now - timedelta(hours=settings.assign_timeout_hours)
    process_cutoff = now - timedelta(hours=settings.process_timeout_hours)
    orders = db.scalars(
        _query().where(
            RepairOrder.status.in_(["REPORTED", "ASSIGNED", "IN_PROGRESS"])
        )
    ).all()
    escalated = 0
    for order in orders:
        stage = order.status
        if stage == "REPORTED":
            reference = order.created_at
            cutoff = assign_cutoff
        elif stage == "ASSIGNED":
            reference = order.assigned_at or order.created_at
            cutoff = process_cutoff
        else:
            reference = order.started_at or order.assigned_at or order.created_at
            cutoff = process_cutoff
        if stage in _escalated_stages(db, order) or reference > cutoff:
            continue
        _add_event(db, order, "ESCALATED", None, f"{ESCALATION_PREFIX}{stage}")
        escalated += 1
        recipients = admin_ids or [order.reporter_id]
        for recipient_id in recipients:
            _notify(
                notification,
                f"repair-{order.id}-escalated-{stage}-{recipient_id}",
                recipient_id,
                "REPAIR_UPDATE",
                order.id,
                "工单已升级",
                f"工单 {order.id} 超时未处理，已升级",
            )
    db.commit()
    return escalated


def _escalated_stages(db: Session, order: RepairOrder) -> set[str]:
    notes = db.scalars(
        select(RepairEvent.note).where(
            RepairEvent.order_id == order.id,
            RepairEvent.event_type == "ESCALATED",
        )
    ).all()
    stages: set[str] = set()
    for note in notes:
        value = note or ""
        if value.startswith(ESCALATION_PREFIX):
            stages.add(value.removeprefix(ESCALATION_PREFIX))
        elif value == "超时未处理":
            # 兼容旧数据：旧事件没有阶段信息，按待派单阶段处理。
            stages.add("REPORTED")
    return stages


def _add_event(
    db: Session,
    order: RepairOrder,
    event_type: str,
    actor_id: int | None,
    note: str | None = None,
) -> None:
    event = RepairEvent(
        order_id=order.id,
        event_type=event_type,
        actor_id=actor_id,
        note=note,
    )
    db.add(event)


def _emit_audit(
    client: AuditClient | None,
    actor_type: str,
    actor_id: str,
    action: str,
    order_id: int,
    summary: dict | None = None,
) -> None:
    if client is None:
        return
    try:
        client.send(
            {
                "event_id": f"m3-{order_id}-{action}-{utcnow().timestamp()}",
                "source": "m3",
                "actor_type": actor_type,
                "actor_id": actor_id,
                "action": action,
                "object_type": "repair_order",
                "object_id": str(order_id),
                "result": "SUCCESS",
                "change_summary": summary or {},
                "request_id": "",
                "occurred_at": now_utc().isoformat() + "Z",
            }
        )
    except ApiError:
        return


def _notify(
    client: NotificationClient | None,
    event_id: str,
    recipient_id: int,
    notification_type: str,
    order_id: int,
    title: str,
    body: str,
) -> None:
    if client is None:
        return
    try:
        client.send(
            {
                "event_id": event_id,
                "source": "m3",
                "recipient_id": recipient_id,
                "type": notification_type,
                "object_type": "repair_order",
                "object_id": str(order_id),
                "content": {"title": title, "body": body},
            }
        )
    except ApiError:
        return
