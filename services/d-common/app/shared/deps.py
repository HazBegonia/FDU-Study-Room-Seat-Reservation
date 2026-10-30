from typing import Annotated

from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.identity.models import User
from app.identity.service import get_user_by_token, permissions_for_user
from app.shared.config import get_settings
from app.shared.db import get_db
from app.shared.errors import ApiError


def extract_bearer(authorization: str | None) -> str | None:
    if not authorization or not authorization.startswith("Bearer "):
        return None
    token = authorization.removeprefix("Bearer ").strip()
    return token or None


def get_current_user(
    authorization: Annotated[str | None, Header()] = None,
    db: Session = Depends(get_db),
) -> User:
    token = extract_bearer(authorization)
    if token is None:
        raise ApiError(401, "AUTH_REQUIRED", "缺少会话令牌")
    user = get_user_by_token(db, token)
    if user is None:
        raise ApiError(401, "AUTH_REQUIRED", "会话无效或已过期")
    return user


def require_permission(code: str):
    def dependency(
        user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> User:
        if code not in permissions_for_user(db, user.id):
            raise ApiError(403, "FORBIDDEN", "没有执行该操作的权限")
        return user

    return dependency


def require_service_token(
    x_service_token: Annotated[str | None, Header(alias="X-Service-Token")] = None,
) -> str:
    settings = get_settings()
    if not x_service_token or x_service_token not in settings.valid_service_tokens:
        raise ApiError(401, "SERVICE_UNAUTHORIZED", "服务令牌无效")
    return x_service_token
