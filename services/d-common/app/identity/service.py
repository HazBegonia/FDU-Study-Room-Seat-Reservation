from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.audit.service import record_event
from app.identity.models import (
    Department,
    Permission,
    RegistrationRequest,
    Role,
    RolePermission,
    User,
    UserRole,
    UserSession,
    utcnow,
)
from app.identity.schemas import (
    AssignRoleRequest,
    CreateRoleRequest,
    CreateUserRequest,
    IntrospectResponse,
    RegistrationCreateRequest,
    ScopeOut,
    UpdateUserRequest,
)
from app.shared.config import get_settings
from app.shared.errors import ApiError
from app.shared.security import hash_password, hash_token, new_token, verify_password


def _user_query():
    return select(User).options(
        selectinload(User.role_links).selectinload(UserRole.role)
    )


def authenticate(db: Session, username: str, password: str) -> User | None:
    user = db.scalar(_user_query().where(User.username == username))
    if user is None or user.status != "ENABLED":
        return None
    if not verify_password(user.password_hash, password):
        return None
    return user


def create_session(db: Session, user: User) -> tuple[str, UserSession]:
    token = new_token()
    session = UserSession(
        user_id=user.id,
        token_hash=hash_token(token),
        expires_at=utcnow() + timedelta(minutes=get_settings().session_ttl_minutes),
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return token, session


def revoke_session(db: Session, token: str) -> None:
    session = db.scalar(select(UserSession).where(UserSession.token_hash == hash_token(token)))
    if session is not None and session.revoked_at is None:
        session.revoked_at = utcnow()
        db.commit()


def get_session_by_token(db: Session, token: str) -> UserSession | None:
    session = db.scalar(select(UserSession).where(UserSession.token_hash == hash_token(token)))
    if session is None or session.revoked_at is not None:
        return None
    if session.expires_at <= utcnow():
        return None
    return session


def get_user_by_token(db: Session, token: str) -> User | None:
    session = get_session_by_token(db, token)
    if session is None:
        return None
    user = db.scalar(_user_query().where(User.id == session.user_id))
    if user is None or user.status != "ENABLED":
        return None
    return user


def permissions_for_user(db: Session, user_id: int) -> set[str]:
    stmt = (
        select(Permission.code)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .join(Role, Role.id == RolePermission.role_id)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(UserRole.user_id == user_id)
    )
    return set(db.scalars(stmt).all())


def roles_for_user(db: Session, user_id: int) -> list[str]:
    stmt = (
        select(Role.code)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(UserRole.user_id == user_id)
    )
    return list(db.scalars(stmt).all())


def scopes_for_user(db: Session, user_id: int) -> list[ScopeOut]:
    stmt = select(UserRole.scope_type, UserRole.scope_id).where(UserRole.user_id == user_id)
    return [
        ScopeOut(scope_type=scope_type, scope_id=scope_id)
        for scope_type, scope_id in db.execute(stmt).all()
    ]


def introspect(db: Session, token: str) -> IntrospectResponse:
    session = get_session_by_token(db, token)
    if session is None:
        return IntrospectResponse(valid=False)
    user = db.scalar(_user_query().where(User.id == session.user_id))
    if user is None or user.status != "ENABLED":
        return IntrospectResponse(valid=False)
    return IntrospectResponse(
        valid=True,
        user_id=user.id,
        department_id=user.department_id,
        roles=roles_for_user(db, user.id),
        permissions=sorted(permissions_for_user(db, user.id)),
        scopes=scopes_for_user(db, user.id),
        expires_at=session.expires_at,
    )


def get_user(db: Session, user_id: int) -> User | None:
    return db.scalar(_user_query().where(User.id == user_id))


def get_role(db: Session, role_id: int) -> Role | None:
    stmt = (
        select(Role)
        .options(selectinload(Role.permission_links).selectinload(RolePermission.permission))
        .where(Role.id == role_id)
    )
    return db.scalar(stmt)


def list_users_by_role(db: Session, role_code: str) -> list[User]:
    stmt = (
        _user_query()
        .join(UserRole, UserRole.user_id == User.id)
        .join(Role, Role.id == UserRole.role_id)
        .where(Role.code == role_code)
    )
    return list(db.scalars(stmt).all())


def list_departments(db: Session) -> list[Department]:
    return list(db.scalars(select(Department).order_by(Department.id)).all())


def list_users(
    db: Session,
    department_id: int | None,
    page: int,
    page_size: int,
) -> tuple[list[User], int]:
    stmt = _user_query()
    if department_id is not None:
        stmt = stmt.where(User.department_id == department_id)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = db.scalars(
        stmt.order_by(User.id).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return list(items), total


def create_user(db: Session, payload: CreateUserRequest) -> User:
    if db.scalar(select(User.id).where(User.username == payload.username)) is not None:
        raise ApiError(409, "USERNAME_EXISTS", "用户名已存在")
    if payload.department_id is not None and db.get(Department, payload.department_id) is None:
        raise ApiError(422, "DEPARTMENT_NOT_FOUND", "院系不存在")
    user = User(
        username=payload.username,
        password_hash=hash_password(payload.password),
        display_name=payload.display_name,
        department_id=payload.department_id,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def update_user(db: Session, user_id: int, payload: UpdateUserRequest) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise ApiError(404, "USER_NOT_FOUND", "用户不存在")
    if payload.display_name is not None:
        user.display_name = payload.display_name
    if payload.department_id is not None:
        if db.get(Department, payload.department_id) is None:
            raise ApiError(422, "DEPARTMENT_NOT_FOUND", "院系不存在")
        user.department_id = payload.department_id
    if payload.status is not None:
        if payload.status not in {"ENABLED", "DISABLED"}:
            raise ApiError(422, "INVALID_STATUS", "状态只能是 ENABLED 或 DISABLED")
        user.status = payload.status
    db.commit()
    db.refresh(user)
    return user


def list_roles(db: Session) -> list[Role]:
    stmt = select(Role).options(
        selectinload(Role.permission_links).selectinload(RolePermission.permission)
    )
    return list(db.scalars(stmt.order_by(Role.id)).all())


def list_permissions(db: Session) -> list[Permission]:
    return list(
        db.scalars(select(Permission).order_by(Permission.module, Permission.code)).all()
    )


def create_role(db: Session, payload: CreateRoleRequest) -> Role:
    if db.scalar(select(Role.id).where(Role.code == payload.code)) is not None:
        raise ApiError(409, "ROLE_EXISTS", "角色已存在")
    permission_codes = set(payload.permission_codes)
    permissions = {
        permission.code: permission
        for permission in db.scalars(
            select(Permission).where(Permission.code.in_(permission_codes))
        ).all()
    }
    unknown = permission_codes - set(permissions)
    if unknown:
        raise ApiError(422, "UNKNOWN_PERMISSION", "存在未登记的权限点", {"codes": sorted(unknown)})
    role = Role(code=payload.code, name=payload.name)
    db.add(role)
    db.flush()
    for permission in permissions.values():
        db.add(RolePermission(role_id=role.id, permission_id=permission.id))
    db.commit()
    db.refresh(role)
    return role


def set_role_permissions(db: Session, role_id: int, codes: list[str]) -> Role:
    role = db.get(Role, role_id)
    if role is None:
        raise ApiError(404, "ROLE_NOT_FOUND", "角色不存在")
    permission_rows = db.scalars(
        select(Permission).where(Permission.code.in_(set(codes)))
    ).all()
    permissions = {permission.code: permission for permission in permission_rows}
    unknown = set(codes) - set(permissions)
    if unknown:
        raise ApiError(422, "UNKNOWN_PERMISSION", "存在未登记的权限点", {"codes": sorted(unknown)})
    for link in list(role.permission_links):
        db.delete(link)
    db.flush()
    for permission in permissions.values():
        db.add(RolePermission(role_id=role.id, permission_id=permission.id))
    db.commit()
    db.refresh(role)
    return role


def assign_role(db: Session, user_id: int, payload: AssignRoleRequest) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise ApiError(404, "USER_NOT_FOUND", "用户不存在")
    if db.get(Role, payload.role_id) is None:
        raise ApiError(404, "ROLE_NOT_FOUND", "角色不存在")
    if payload.scope_type not in {"global", "department", "space"}:
        raise ApiError(422, "INVALID_SCOPE", "范围类型不合法")
    db.add(
        UserRole(
            user_id=user_id,
            role_id=payload.role_id,
            scope_type=payload.scope_type,
            scope_id=payload.scope_id,
        )
    )
    db.commit()
    return user


def create_registration_request(
    db: Session,
    payload: RegistrationCreateRequest,
    request_id: str = "",
) -> RegistrationRequest:
    username = payload.username.strip().lower()
    if db.scalar(select(User.id).where(func.lower(User.username) == username)) is not None:
        raise ApiError(409, "REGISTRATION_UNAVAILABLE", "该用户名暂不可用")
    pending = db.scalar(
        select(RegistrationRequest.id).where(
            func.lower(RegistrationRequest.username) == username,
            RegistrationRequest.status == "PENDING",
        )
    )
    if pending is not None:
        raise ApiError(409, "REGISTRATION_PENDING", "该用户名已有待审核申请")

    department = db.get(Department, payload.department_id)
    if department is None:
        raise ApiError(422, "DEPARTMENT_NOT_FOUND", "院系不存在")

    request = RegistrationRequest(
        username=username,
        password_hash=hash_password(payload.password),
        display_name=payload.display_name.strip(),
        department_id=department.id,
        status="PENDING",
    )
    db.add(request)
    db.flush()
    record_event(
        db,
        source="d",
        actor_type="PUBLIC",
        actor_id=request.username,
        action="d.registration.submit",
        object_type="registration_request",
        object_id=str(request.id),
        change_summary={
            "username": request.username,
            "department_id": request.department_id,
        },
        request_id=request_id,
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, "REGISTRATION_PENDING", "该用户名已有待审核申请") from exc
    db.refresh(request)
    return request


def list_registration_requests(
    db: Session,
    status: str | None,
    page: int,
    page_size: int,
) -> tuple[list[RegistrationRequest], int]:
    stmt = select(RegistrationRequest).options(
        selectinload(RegistrationRequest.department)
    )
    if status is not None:
        stmt = stmt.where(RegistrationRequest.status == status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = db.scalars(
        stmt.order_by(RegistrationRequest.created_at.desc(), RegistrationRequest.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return list(items), total


def _get_registration_for_update(
    db: Session,
    request_id: int,
) -> RegistrationRequest:
    request = db.scalar(
        select(RegistrationRequest)
        .options(selectinload(RegistrationRequest.department))
        .where(RegistrationRequest.id == request_id)
        .with_for_update()
    )
    if request is None:
        raise ApiError(404, "REGISTRATION_NOT_FOUND", "注册申请不存在")
    if request.status != "PENDING":
        raise ApiError(409, "REGISTRATION_DECIDED", "该注册申请已处理")
    return request


def approve_registration_request(
    db: Session,
    registration_id: int,
    reviewer: User,
    note: str | None,
    request_id: str = "",
) -> User:
    request = _get_registration_for_update(db, registration_id)
    if (
        db.scalar(
            select(User.id).where(func.lower(User.username) == request.username)
        )
        is not None
    ):
        raise ApiError(409, "USERNAME_TAKEN", "该用户名已被占用，请驳回该申请")
    role = db.scalar(select(Role).where(Role.code == "student"))
    if role is None:
        raise ApiError(500, "ROLE_MISSING", "学生角色未初始化")

    user = User(
        username=request.username,
        password_hash=request.password_hash,
        display_name=request.display_name,
        department_id=request.department_id,
        status="ENABLED",
    )
    db.add(user)
    db.flush()
    db.add(UserRole(user_id=user.id, role_id=role.id, scope_type="global"))

    request.status = "APPROVED"
    request.review_note = note
    request.reviewed_by = reviewer.id
    request.reviewed_at = utcnow()
    record_event(
        db,
        source="d",
        actor_type="USER",
        actor_id=str(reviewer.id),
        action="d.registration.approve",
        object_type="registration_request",
        object_id=str(request.id),
        change_summary={
            "username": user.username,
            "user_id": user.id,
            "note": note,
        },
        request_id=request_id,
    )
    db.commit()
    db.refresh(user)
    _notify_registration_approved(db, user, request)
    return user


def reject_registration_request(
    db: Session,
    registration_id: int,
    reviewer: User,
    reason: str,
    request_id: str = "",
) -> RegistrationRequest:
    request = _get_registration_for_update(db, registration_id)
    request.status = "REJECTED"
    request.review_note = reason.strip()
    request.reviewed_by = reviewer.id
    request.reviewed_at = utcnow()
    record_event(
        db,
        source="d",
        actor_type="USER",
        actor_id=str(reviewer.id),
        action="d.registration.reject",
        object_type="registration_request",
        object_id=str(request.id),
        change_summary={"username": request.username, "reason": request.review_note},
        request_id=request_id,
    )
    db.commit()
    db.refresh(request)
    return request


def _notify_registration_approved(
    db: Session,
    user: User,
    request: RegistrationRequest,
) -> None:
    # 本地导入避免 identity 与 notification 子域模块级循环依赖。
    from app.notification.schemas import NotificationRequest as NotificationPayload
    from app.notification.service import create_notification

    try:
        create_notification(
            db,
            NotificationPayload(
                event_id=f"registration-{request.id}-approved",
                source="d",
                recipient_id=user.id,
                type="ACCOUNT_APPROVED",
                object_type="user",
                object_id=str(user.id),
                content={
                    "title": "账号审核已通过",
                    "body": (
                        f"{user.display_name}，你的账号 {user.username} 已通过审核，"
                        "现在可以使用登录页进入校园资源服务平台。"
                    ),
                },
            ),
        )
    except ApiError:
        # 通知失败不回收已通过的账号；通知服务自身会记录失败结果。
        return
