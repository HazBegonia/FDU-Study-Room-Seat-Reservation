from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.application.schemas import (
    ApplicationOut,
    ApplicationPage,
    ApprovalFlowIn,
    ApprovalFlowOut,
    CreateApplicationRequest,
    DecisionRequest,
)
from app.application.service import (
    approve,
    cancel,
    create_application,
    get_application,
    get_approval_flow,
    list_all_applications,
    list_my_applications,
    list_pending,
    list_reviewed_applications,
    reject,
    set_approval_flow,
)
from app.audit_client import AuditClient, get_audit_client
from app.d_client import DClient, get_d_client
from app.m1_client import M1Client, get_m1_client
from app.notification_client import NotificationClient, get_notification_client
from app.shared.db import get_db
from app.shared.deps import UserContext, get_current_user, require_permission

router = APIRouter()


@router.post(
    "/api/v1/applications",
    response_model=ApplicationOut,
    status_code=201,
    tags=["applications"],
)
def create_application_endpoint(
    payload: CreateApplicationRequest,
    user: UserContext = Depends(require_permission("m2.application.create")),
    d_client: DClient = Depends(get_d_client),
    m1_client: M1Client = Depends(get_m1_client),
    audit: AuditClient = Depends(get_audit_client),
    db: Session = Depends(get_db),
) -> ApplicationOut:
    return ApplicationOut.model_validate(
        create_application(db, user, d_client, m1_client, payload, audit)
    )


@router.get(
    "/api/v1/applications/me",
    response_model=ApplicationPage,
    tags=["applications"],
)
def list_my_applications_endpoint(
    status: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    user: UserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApplicationPage:
    items, total = list_my_applications(db, user, status, page, page_size)
    return ApplicationPage(
        items=[ApplicationOut.model_validate(item) for item in items],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get(
    "/api/v1/approval-flows",
    response_model=ApprovalFlowOut,
    tags=["approval-flows"],
)
def get_approval_flow_endpoint(
    space_id: int | None = None,
    _user: UserContext = Depends(require_permission("m2.application.approve")),
    db: Session = Depends(get_db),
) -> ApprovalFlowOut:
    return ApprovalFlowOut(**get_approval_flow(db, space_id))


@router.put(
    "/api/v1/approval-flows",
    response_model=ApprovalFlowOut,
    tags=["approval-flows"],
)
def set_approval_flow_endpoint(
    payload: ApprovalFlowIn,
    _user: UserContext = Depends(require_permission("d.role.manage")),
    db: Session = Depends(get_db),
) -> ApprovalFlowOut:
    return ApprovalFlowOut(
        **set_approval_flow(db, payload.space_id, payload.steps)
    )


@router.get(
    "/api/v1/applications",
    response_model=ApplicationPage,
    tags=["applications"],
)
def list_all_applications_endpoint(
    status: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    user: UserContext = Depends(require_permission("m2.application.read_all")),
    db: Session = Depends(get_db),
) -> ApplicationPage:
    items, total = list_all_applications(db, user, status, page, page_size)
    return ApplicationPage(
        items=[ApplicationOut.model_validate(item) for item in items],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get(
    "/api/v1/applications/pending",
    response_model=ApplicationPage,
    tags=["applications"],
)
def list_pending_endpoint(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    user: UserContext = Depends(require_permission("m2.application.approve")),
    db: Session = Depends(get_db),
) -> ApplicationPage:
    items, total = list_pending(db, user, page, page_size)
    return ApplicationPage(
        items=[ApplicationOut.model_validate(item) for item in items],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get(
    "/api/v1/applications/reviewed",
    response_model=ApplicationPage,
    tags=["applications"],
)
def list_reviewed_applications_endpoint(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    user: UserContext = Depends(require_permission("m2.application.approve")),
    db: Session = Depends(get_db),
) -> ApplicationPage:
    items, total = list_reviewed_applications(db, user, page, page_size)
    return ApplicationPage(
        items=[ApplicationOut.model_validate(item) for item in items],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get(
    "/api/v1/applications/{application_id}",
    response_model=ApplicationOut,
    tags=["applications"],
)
def get_application_endpoint(
    application_id: int,
    user: UserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApplicationOut:
    return ApplicationOut.model_validate(get_application(db, user, application_id))


@router.post(
    "/api/v1/applications/{application_id}/cancel",
    response_model=ApplicationOut,
    tags=["applications"],
)
def cancel_application_endpoint(
    application_id: int,
    user: UserContext = Depends(get_current_user),
    m1_client: M1Client = Depends(get_m1_client),
    notification: NotificationClient = Depends(get_notification_client),
    audit: AuditClient = Depends(get_audit_client),
    db: Session = Depends(get_db),
) -> ApplicationOut:
    return ApplicationOut.model_validate(
        cancel(db, user, m1_client, application_id, notification, audit)
    )


@router.post(
    "/api/v1/applications/{application_id}/approve",
    response_model=ApplicationOut,
    tags=["applications"],
)
def approve_application_endpoint(
    application_id: int,
    payload: DecisionRequest,
    user: UserContext = Depends(require_permission("m2.application.approve")),
    m1_client: M1Client = Depends(get_m1_client),
    notification: NotificationClient = Depends(get_notification_client),
    audit: AuditClient = Depends(get_audit_client),
    db: Session = Depends(get_db),
) -> ApplicationOut:
    return ApplicationOut.model_validate(
        approve(db, user, m1_client, application_id, payload, notification, audit)
    )


@router.post(
    "/api/v1/applications/{application_id}/reject",
    response_model=ApplicationOut,
    tags=["applications"],
)
def reject_application_endpoint(
    application_id: int,
    payload: DecisionRequest,
    user: UserContext = Depends(require_permission("m2.application.approve")),
    notification: NotificationClient = Depends(get_notification_client),
    audit: AuditClient = Depends(get_audit_client),
    db: Session = Depends(get_db),
) -> ApplicationOut:
    return ApplicationOut.model_validate(
        reject(db, user, application_id, payload, notification, audit)
    )
