from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from sqlalchemy.orm import Session

from app.audit.service import record_event
from app.identity.models import User
from app.identity.schemas import (
    AssignRoleRequest,
    CreateRoleRequest,
    CreateUserRequest,
    DepartmentOut,
    IntrospectRequest,
    IntrospectResponse,
    LoginRequest,
    PermissionOut,
    RoleOut,
    RolePermissionsRequest,
    SessionOut,
    UpdateUserRequest,
    UserOut,
    UserPage,
)
from app.identity.service import (
    assign_role,
    authenticate,
    create_role,
    create_session,
    create_user,
    get_role,
    get_session_by_token,
    get_user,
    get_user_by_token,
    introspect,
    list_departments,
    list_permissions,
    list_roles,
    list_users,
    list_users_by_role,
    revoke_session,
    set_role_permissions,
    update_user,
)
from app.shared.db import get_db
from app.shared.deps import (
    extract_bearer,
    get_current_user,
    require_permission,
    require_service_token,
)
from app.shared.errors import ApiError

router = APIRouter()


@router.post("/api/v1/auth/login", response_model=SessionOut, tags=["auth"])
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> SessionOut:
    user = authenticate(db, payload.username, payload.password)
    if user is None:
        raise ApiError(401, "AUTH_FAILED", "用户名或密码错误")
    token, session = create_session(db, user)
    current = get_user_by_token(db, token)
    if current is None:
        raise ApiError(401, "AUTH_FAILED", "无法建立会话")
    return SessionOut(
        token=token,
        expires_at=session.expires_at,
        user=UserOut.from_user(current),
    )


@router.post("/api/v1/auth/logout", status_code=204, tags=["auth"])
def logout(
    authorization: Annotated[str | None, Header()] = None,
    db: Session = Depends(get_db),
) -> Response:
    token = extract_bearer(authorization)
    if token is None or get_session_by_token(db, token) is None:
        raise ApiError(401, "AUTH_REQUIRED", "会话无效或已过期")
    revoke_session(db, token)
    return Response(status_code=204)


@router.get("/api/v1/auth/me", response_model=UserOut, tags=["auth"])
def me(user: User = Depends(get_current_user)) -> UserOut:
    return UserOut.from_user(user)


@router.get(
    "/api/v1/departments",
    response_model=list[DepartmentOut],
    tags=["departments"],
)
def list_departments_endpoint(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> list[DepartmentOut]:
    return [
        DepartmentOut.model_validate(department)
        for department in list_departments(db)
    ]


@router.post(
    "/internal/v1/auth/introspect",
    response_model=IntrospectResponse,
    tags=["internal"],
)
def introspect_token(
    payload: IntrospectRequest,
    db: Session = Depends(get_db),
    _service: str = Depends(require_service_token),
) -> IntrospectResponse:
    return introspect(db, payload.token)


@router.get(
    "/internal/v1/users",
    response_model=list[UserOut],
    tags=["internal"],
)
def list_users_by_role_endpoint(
    role: str,
    db: Session = Depends(get_db),
    _service: str = Depends(require_service_token),
) -> list[UserOut]:
    return [UserOut.from_user(user) for user in list_users_by_role(db, role)]


@router.get("/api/v1/users", response_model=UserPage, tags=["users"])
def list_users_endpoint(
    department_id: int | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _user: User = Depends(require_permission("d.user.manage")),
) -> UserPage:
    items, total = list_users(db, department_id, page, page_size)
    return UserPage(
        items=[UserOut.from_user(item) for item in items],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.post("/api/v1/users", response_model=UserOut, status_code=201, tags=["users"])
def create_user_endpoint(
    payload: CreateUserRequest,
    request: Request,
    db: Session = Depends(get_db),
    _user: User = Depends(require_permission("d.user.manage")),
) -> UserOut:
    created = create_user(db, payload)
    record_event(
        db,
        source="d",
        actor_type="USER",
        actor_id=str(_user.id),
        action="d.user.create",
        object_type="user",
        object_id=str(created.id),
        change_summary={"username": created.username},
        request_id=request.state.request_id,
    )
    db.commit()
    loaded = get_user(db, created.id)
    if loaded is None:
        raise ApiError(500, "INTERNAL_ERROR", "创建用户后读取失败")
    return UserOut.from_user(loaded)


@router.patch("/api/v1/users/{user_id}", response_model=UserOut, tags=["users"])
def update_user_endpoint(
    user_id: int,
    payload: UpdateUserRequest,
    request: Request,
    db: Session = Depends(get_db),
    _user: User = Depends(require_permission("d.user.manage")),
) -> UserOut:
    update_user(db, user_id, payload)
    record_event(
        db,
        source="d",
        actor_type="USER",
        actor_id=str(_user.id),
        action="d.user.update",
        object_type="user",
        object_id=str(user_id),
        change_summary=payload.model_dump(exclude_none=True),
        request_id=request.state.request_id,
    )
    db.commit()
    loaded = get_user(db, user_id)
    if loaded is None:
        raise ApiError(404, "USER_NOT_FOUND", "用户不存在")
    return UserOut.from_user(loaded)


@router.get(
    "/api/v1/permissions",
    response_model=list[PermissionOut],
    tags=["roles"],
)
def list_permissions_endpoint(
    db: Session = Depends(get_db),
    _user: User = Depends(require_permission("d.role.manage")),
) -> list[PermissionOut]:
    return [
        PermissionOut.model_validate(permission)
        for permission in list_permissions(db)
    ]


@router.get("/api/v1/roles", response_model=list[RoleOut], tags=["roles"])
def list_roles_endpoint(
    db: Session = Depends(get_db),
    _user: User = Depends(require_permission("d.role.manage")),
) -> list[RoleOut]:
    return [RoleOut.from_role(role) for role in list_roles(db)]


@router.post("/api/v1/roles", response_model=RoleOut, status_code=201, tags=["roles"])
def create_role_endpoint(
    payload: CreateRoleRequest,
    request: Request,
    db: Session = Depends(get_db),
    _user: User = Depends(require_permission("d.role.manage")),
) -> RoleOut:
    created = create_role(db, payload)
    record_event(
        db,
        source="d",
        actor_type="USER",
        actor_id=str(_user.id),
        action="d.role.create",
        object_type="role",
        object_id=str(created.id),
        change_summary={"code": created.code, "permissions": payload.permission_codes},
        request_id=request.state.request_id,
    )
    db.commit()
    loaded = get_role(db, created.id)
    if loaded is None:
        raise ApiError(500, "INTERNAL_ERROR", "创建角色后读取失败")
    return RoleOut.from_role(loaded)


@router.put("/api/v1/roles/{role_id}/permissions", response_model=RoleOut, tags=["roles"])
def set_role_permissions_endpoint(
    role_id: int,
    payload: RolePermissionsRequest,
    request: Request,
    db: Session = Depends(get_db),
    _user: User = Depends(require_permission("d.role.manage")),
) -> RoleOut:
    set_role_permissions(db, role_id, payload.permission_codes)
    record_event(
        db,
        source="d",
        actor_type="USER",
        actor_id=str(_user.id),
        action="d.role.permissions.set",
        object_type="role",
        object_id=str(role_id),
        change_summary={"permissions": payload.permission_codes},
        request_id=request.state.request_id,
    )
    db.commit()
    loaded = get_role(db, role_id)
    if loaded is None:
        raise ApiError(404, "ROLE_NOT_FOUND", "角色不存在")
    return RoleOut.from_role(loaded)


@router.post("/api/v1/users/{user_id}/roles", response_model=UserOut, tags=["roles"])
def assign_role_endpoint(
    user_id: int,
    payload: AssignRoleRequest,
    request: Request,
    db: Session = Depends(get_db),
    _user: User = Depends(require_permission("d.role.manage")),
) -> UserOut:
    assign_role(db, user_id, payload)
    record_event(
        db,
        source="d",
        actor_type="USER",
        actor_id=str(_user.id),
        action="d.user.role.assign",
        object_type="user",
        object_id=str(user_id),
        change_summary=payload.model_dump(),
        request_id=request.state.request_id,
    )
    db.commit()
    loaded = get_user(db, user_id)
    if loaded is None:
        raise ApiError(404, "USER_NOT_FOUND", "用户不存在")
    return UserOut.from_user(loaded)
