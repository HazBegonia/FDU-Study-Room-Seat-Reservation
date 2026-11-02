from datetime import datetime, timedelta

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session, selectinload

from app.application.events import audit as audit_event
from app.application.events import notify
from app.application.models import ApprovalFlow, ApprovalStep, RoomApplication, utcnow
from app.application.schemas import CreateApplicationRequest, DecisionRequest
from app.audit_client import AuditClient
from app.d_client import DClient
from app.m1_client import M1Client
from app.notification_client import NotificationClient
from app.shared.config import get_settings
from app.shared.deps import UserContext
from app.shared.errors import ApiError
from app.shared.time import is_whole_hour, now_utc, to_utc_naive

DEFAULT_FLOW = ["room_admin"]
ALLOWED_APPROVER_ROLES = {"room_admin"}


def _iso(value: datetime) -> str:
    return to_utc_naive(value).isoformat() + "Z"


def _app_query():
    return select(RoomApplication).options(selectinload(RoomApplication.steps))


def _validate_interval(start_at: datetime, end_at: datetime) -> tuple[datetime, datetime]:
    start = to_utc_naive(start_at)
    end = to_utc_naive(end_at)
    if not is_whole_hour(start) or not is_whole_hour(end):
        raise ApiError(422, "TIME_RANGE_INVALID", "申请时间必须以整点为单位")
    if end <= start:
        raise ApiError(422, "TIME_RANGE_INVALID", "结束时间必须晚于开始时间")
    if start < now_utc() - timedelta(minutes=1):
        raise ApiError(422, "TIME_RANGE_INVALID", "不能申请过去的时间")
    return start, end


def _flow_for_space(db: Session, space_id: int) -> list[str]:
    flow = db.scalar(select(ApprovalFlow).where(ApprovalFlow.space_id == space_id))
    if flow is None:
        flow = db.scalar(select(ApprovalFlow).where(ApprovalFlow.space_id.is_(None)))
    if flow is None or not flow.steps:
        return list(DEFAULT_FLOW)
    return list(flow.steps)


def get_approval_flow(db: Session, space_id: int | None = None) -> dict:
    condition = (
        ApprovalFlow.space_id.is_(None)
        if space_id is None
        else ApprovalFlow.space_id == space_id
    )
    flow = db.scalar(select(ApprovalFlow).where(condition))
    if flow is None:
        return {"space_id": space_id, "steps": list(DEFAULT_FLOW)}
    return {"space_id": flow.space_id, "steps": list(flow.steps)}


def set_approval_flow(
    db: Session,
    space_id: int | None,
    steps: list[str],
) -> dict:
    unknown = set(steps) - ALLOWED_APPROVER_ROLES
    if unknown:
        raise ApiError(
            422,
            "INVALID_APPROVER_ROLE",
            "审批角色不合法",
            {"roles": sorted(unknown)},
        )
    condition = (
        ApprovalFlow.space_id.is_(None)
        if space_id is None
        else ApprovalFlow.space_id == space_id
    )
    flow = db.scalar(select(ApprovalFlow).where(condition))
    if flow is None:
        flow = ApprovalFlow(space_id=space_id, steps=steps)
        db.add(flow)
    else:
        flow.steps = steps
    db.commit()
    db.refresh(flow)
    return {"space_id": flow.space_id, "steps": list(flow.steps)}


def _deadline() -> datetime:
    return now_utc() + timedelta(hours=get_settings().approval_timeout_hours)


def _current_step(application: RoomApplication) -> ApprovalStep:
    for step in application.steps:
        if step.step_no == application.current_step:
            return step
    raise ApiError(500, "INTERNAL_ERROR", "审批步骤缺失")


def _allowed_space_ids(user: UserContext) -> set[int] | None:
    if "super_admin" in user.roles or "operations_admin" in user.roles:
        return None
    if any(scope_type == "global" for scope_type, _ in user.scopes):
        return None
    return {
        scope_id
        for scope_type, scope_id in user.scopes
        if scope_type == "space" and scope_id is not None
    }


def _scope_allows(user: UserContext, space_id: int) -> bool:
    allowed = _allowed_space_ids(user)
    return allowed is None or space_id in allowed


def _ensure_approver(user: UserContext, application: RoomApplication, step: ApprovalStep) -> None:
    if application.applicant_id == user.user_id:
        raise ApiError(403, "SELF_APPROVAL_FORBIDDEN", "不能审批自己提交的申请")
    if step.approver_role not in user.roles and "super_admin" not in user.roles:
        raise ApiError(403, "FORBIDDEN", "当前用户不是该步骤的审批人")
    if not _scope_allows(user, application.space_id):
        raise ApiError(403, "FORBIDDEN", "该申请不在你的管理范围内")


def create_application(
    db: Session,
    user: UserContext,
    d_client: DClient,
    m1_client: M1Client,
    payload: CreateApplicationRequest,
    audit: AuditClient | None = None,
) -> RoomApplication:
    start, end = _validate_interval(payload.start_at, payload.end_at)
    space = d_client.get_space(user.token, payload.space_id)
    if space.get("status") != "ENABLED":
        raise ApiError(409, "SPACE_UNAVAILABLE", "空间已停用")
    availability = m1_client.availability(payload.space_id, _iso(start), _iso(end))
    if not availability.get("available", False):
        raise ApiError(409, "SPACE_UNAVAILABLE", "该时段已被占用")

    application = RoomApplication(
        applicant_id=user.user_id,
        space_id=payload.space_id,
        start_at=start,
        end_at=end,
        purpose=payload.purpose,
        expected_people=payload.expected_people,
        status="PENDING",
        current_step=1,
    )
    db.add(application)
    db.flush()
    deadline = _deadline()
    for index, role in enumerate(_flow_for_space(db, payload.space_id), start=1):
        db.add(
            ApprovalStep(
                application_id=application.id,
                step_no=index,
                approver_role=role,
                decision="PENDING",
                deadline_at=deadline,
            )
        )
    db.commit()
    db.refresh(application)
    audit_event(
        audit,
        actor_type="USER",
        actor_id=str(user.user_id),
        action="m2.application.create",
        application_id=application.id,
        summary={
            "space_id": application.space_id,
            "start_at": application.start_at.isoformat(),
            "end_at": application.end_at.isoformat(),
        },
    )
    return application


def get_application(db: Session, user: UserContext, application_id: int) -> RoomApplication:
    application = db.scalar(_app_query().where(RoomApplication.id == application_id))
    if application is None:
        raise ApiError(404, "APPLICATION_NOT_FOUND", "申请不存在")
    if (
        application.applicant_id != user.user_id
        and "m2.application.read_all" not in user.permissions
        and not ({"room_admin", "operations_admin", "super_admin"} & user.roles)
    ):
        raise ApiError(403, "FORBIDDEN", "无权查看该申请")
    if (
        application.applicant_id != user.user_id
        and "room_admin" in user.roles
        and not _scope_allows(user, application.space_id)
    ):
        raise ApiError(403, "FORBIDDEN", "该申请不在你的管理范围内")
    return application


def list_my_applications(
    db: Session,
    user: UserContext,
    status: str | None,
    page: int,
    page_size: int,
) -> tuple[list[RoomApplication], int]:
    stmt = _app_query().where(RoomApplication.applicant_id == user.user_id)
    if status is not None:
        stmt = stmt.where(RoomApplication.status == status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = db.scalars(
        stmt.order_by(RoomApplication.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return list(items), total


def list_all_applications(
    db: Session,
    user: UserContext,
    status: str | None,
    page: int,
    page_size: int,
) -> tuple[list[RoomApplication], int]:
    stmt = _app_query()
    if status is not None:
        stmt = stmt.where(RoomApplication.status == status)
    allowed = _allowed_space_ids(user)
    if allowed is not None:
        if not allowed:
            return [], 0
        stmt = stmt.where(RoomApplication.space_id.in_(allowed))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = db.scalars(
        stmt.order_by(RoomApplication.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return list(items), total


def list_reviewed_applications(
    db: Session,
    user: UserContext,
    page: int,
    page_size: int,
) -> tuple[list[RoomApplication], int]:
    reviewed = (
        select(ApprovalStep.id)
        .where(
            ApprovalStep.application_id == RoomApplication.id,
            ApprovalStep.approver_id == user.user_id,
            ApprovalStep.decision.in_(["APPROVED", "REJECTED"]),
        )
        .exists()
    )
    stmt = _app_query().where(reviewed)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = db.scalars(
        stmt.order_by(RoomApplication.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return list(items), total


def list_pending(
    db: Session,
    user: UserContext,
    page: int,
    page_size: int,
) -> tuple[list[RoomApplication], int]:
    stmt = (
        _app_query()
        .join(
            ApprovalStep,
            and_(
                ApprovalStep.application_id == RoomApplication.id,
                ApprovalStep.step_no == RoomApplication.current_step,
            ),
        )
        .where(
            RoomApplication.status == "PENDING",
            RoomApplication.applicant_id != user.user_id,
        )
    )
    if "super_admin" not in user.roles:
        stmt = stmt.where(ApprovalStep.approver_role.in_(user.roles))
    allowed = _allowed_space_ids(user)
    if allowed is not None:
        if not allowed:
            return [], 0
        stmt = stmt.where(RoomApplication.space_id.in_(allowed))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = db.scalars(
        stmt.order_by(RoomApplication.created_at)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return list(items), total


def approve(
    db: Session,
    user: UserContext,
    m1_client: M1Client,
    application_id: int,
    payload: DecisionRequest,
    notification: NotificationClient | None = None,
    audit: AuditClient | None = None,
) -> RoomApplication:
    application = get_application(db, user, application_id)
    if application.status != "PENDING":
        raise ApiError(409, "INVALID_STATE", "当前申请不在待审批状态")
    step = _current_step(application)
    _ensure_approver(user, application, step)
    last_step = step.step_no == max(item.step_no for item in application.steps)

    if last_step:
        availability = m1_client.availability(
            application.space_id,
            _iso(application.start_at),
            _iso(application.end_at),
        )
        if not availability.get("available", False):
            raise ApiError(409, "SPACE_UNAVAILABLE", "该时段已被占用")
        m1_client.create_restriction(
            {
                "source": "M2_ROOM",
                "source_ref": str(application.id),
                "scope_type": "space",
                "scope_id": application.space_id,
                "start_at": _iso(application.start_at),
                "end_at": _iso(application.end_at),
            },
            idempotency_key=f"m2-{application.id}-approve",
        )

    step.decision = "APPROVED"
    step.approver_id = user.user_id
    step.comment = payload.comment
    step.decided_at = utcnow()
    if last_step:
        application.status = "APPROVED"
    else:
        application.current_step += 1
        next_step = _current_step(application)
        next_step.deadline_at = _deadline()
    db.commit()
    db.refresh(application)

    if application.status == "APPROVED":
        notify(
            notification,
            event_id=f"m2-{application.id}-approved",
            recipient_id=application.applicant_id,
            notification_type="APPLICATION_RESULT",
            application_id=application.id,
            title="整教室申请已批准",
            body=f"空间 {application.space_id} 的申请已批准",
        )
    audit_event(
        audit,
        actor_type="USER",
        actor_id=str(user.user_id),
        action="m2.application.approve",
        application_id=application.id,
        summary={"step": step.step_no, "status": application.status},
    )
    return application


def reject(
    db: Session,
    user: UserContext,
    application_id: int,
    payload: DecisionRequest,
    notification: NotificationClient | None = None,
    audit: AuditClient | None = None,
) -> RoomApplication:
    application = get_application(db, user, application_id)
    if application.status != "PENDING":
        raise ApiError(409, "INVALID_STATE", "当前申请不在待审批状态")
    step = _current_step(application)
    _ensure_approver(user, application, step)
    step.decision = "REJECTED"
    step.approver_id = user.user_id
    step.comment = payload.comment
    step.decided_at = utcnow()
    application.status = "REJECTED"
    db.commit()
    db.refresh(application)
    notify(
        notification,
        event_id=f"m2-{application.id}-rejected",
        recipient_id=application.applicant_id,
        notification_type="APPLICATION_RESULT",
        application_id=application.id,
        title="整教室申请已驳回",
        body=f"空间 {application.space_id} 的申请已被驳回",
    )
    audit_event(
        audit,
        actor_type="USER",
        actor_id=str(user.user_id),
        action="m2.application.reject",
        application_id=application.id,
        summary={"step": step.step_no, "status": application.status},
    )
    return application


def cancel(
    db: Session,
    user: UserContext,
    m1_client: M1Client,
    application_id: int,
    notification: NotificationClient | None = None,
    audit: AuditClient | None = None,
) -> RoomApplication:
    application = get_application(db, user, application_id)
    if application.applicant_id != user.user_id and "super_admin" not in user.roles:
        raise ApiError(403, "FORBIDDEN", "只能撤销本人的申请")
    if application.status not in {"PENDING", "APPROVED"}:
        raise ApiError(409, "INVALID_STATE", "当前状态不能撤销")
    if application.status == "APPROVED":
        m1_client.release_restriction("M2_ROOM", str(application.id))
    application.status = "CANCELLED"
    db.commit()
    db.refresh(application)
    notify(
        notification,
        event_id=f"m2-{application.id}-cancelled",
        recipient_id=application.applicant_id,
        notification_type="APPLICATION_RESULT",
        application_id=application.id,
        title="整教室申请已撤销",
        body=f"空间 {application.space_id} 的申请已撤销",
    )
    audit_event(
        audit,
        actor_type="USER",
        actor_id=str(user.user_id),
        action="m2.application.cancel",
        application_id=application.id,
    )
    return application


def process_expired(
    db: Session,
    at: datetime | None = None,
    notification: NotificationClient | None = None,
    audit: AuditClient | None = None,
) -> int:
    now = at or now_utc()
    applications = db.scalars(
        _app_query()
        .join(
            ApprovalStep,
            and_(
                ApprovalStep.application_id == RoomApplication.id,
                ApprovalStep.step_no == RoomApplication.current_step,
            ),
        )
        .where(
            RoomApplication.status == "PENDING",
            ApprovalStep.deadline_at.is_not(None),
            ApprovalStep.deadline_at <= now,
        )
    ).all()
    for application in applications:
        step = _current_step(application)
        step.decision = "EXPIRED"
        step.decided_at = now
        application.status = "EXPIRED"
        notify(
            notification,
            event_id=f"m2-{application.id}-expired",
            recipient_id=application.applicant_id,
            notification_type="APPLICATION_RESULT",
            application_id=application.id,
            title="整教室申请已过期",
            body=f"空间 {application.space_id} 的申请因审批超时已过期",
        )
        audit_event(
            audit,
            actor_type="SYSTEM",
            actor_id="m2-job",
            action="m2.application.expire",
            application_id=application.id,
            summary={"step": step.step_no},
        )
    db.commit()
    return len(applications)
