from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header

from app.d_client import DClient, get_d_client
from app.shared.errors import ApiError


@dataclass(frozen=True)
class UserContext:
    token: str
    user_id: int
    department_id: int | None
    roles: set[str]
    permissions: set[str]
    scopes: tuple[tuple[str, int | None], ...] = ()


def extract_bearer(authorization: str | None) -> str | None:
    if not authorization or not authorization.startswith("Bearer "):
        return None
    token = authorization.removeprefix("Bearer ").strip()
    return token or None


def get_current_user(
    authorization: Annotated[str | None, Header()] = None,
    client: DClient = Depends(get_d_client),
) -> UserContext:
    token = extract_bearer(authorization)
    if token is None:
        raise ApiError(401, "AUTH_REQUIRED", "缺少会话令牌")
    data = client.introspect(token)
    if not data.get("valid") or data.get("user_id") is None:
        raise ApiError(401, "AUTH_REQUIRED", "会话无效或已过期")
    return UserContext(
        token=token,
        user_id=int(data["user_id"]),
        department_id=data.get("department_id"),
        roles=set(data.get("roles", [])),
        permissions=set(data.get("permissions", [])),
        scopes=tuple(
            (item.get("scope_type", ""), item.get("scope_id"))
            for item in data.get("scopes", [])
        ),
    )


def require_permission(code: str):
    def dependency(user: UserContext = Depends(get_current_user)) -> UserContext:
        if code not in user.permissions:
            raise ApiError(403, "FORBIDDEN", "没有执行该操作的权限")
        return user

    return dependency
