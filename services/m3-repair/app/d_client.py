from functools import lru_cache
from typing import Any

import httpx

from app.shared.config import Settings, get_settings
from app.shared.errors import ApiError


class DClient:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._client = httpx.Client(base_url=self.settings.d_base_url, timeout=5.0)

    def introspect(self, token: str) -> dict[str, Any]:
        try:
            response = self._client.post(
                "/internal/v1/auth/introspect",
                json={"token": token},
                headers={"X-Service-Token": self.settings.d_service_token},
            )
        except httpx.HTTPError as exc:
            raise ApiError(503, "DEPENDENCY_UNAVAILABLE", "身份服务不可用") from exc
        if response.status_code == 503:
            raise ApiError(503, "DEPENDENCY_UNAVAILABLE", "身份服务不可用")
        if response.status_code != 200:
            raise ApiError(401, "AUTH_REQUIRED", "会话无效或已过期")
        return response.json()

    def list_users_by_role(self, role_code: str) -> list[dict[str, Any]]:
        try:
            response = self._client.get(
                "/internal/v1/users",
                params={"role": role_code},
                headers={"X-Service-Token": self.settings.d_service_token},
            )
        except httpx.HTTPError as exc:
            raise ApiError(503, "DEPENDENCY_UNAVAILABLE", "身份服务不可用") from exc
        if response.status_code >= 500:
            raise ApiError(503, "DEPENDENCY_UNAVAILABLE", "身份服务不可用")
        if response.status_code != 200:
            raise ApiError(502, "UPSTREAM_ERROR", "身份服务返回异常")
        return list(response.json())

    def get_space(self, token: str, space_id: int) -> dict[str, Any]:
        try:
            response = self._client.get(
                f"/api/v1/spaces/{space_id}",
                headers={"Authorization": f"Bearer {token}"},
            )
        except httpx.HTTPError as exc:
            raise ApiError(503, "DEPENDENCY_UNAVAILABLE", "主数据服务不可用") from exc
        if response.status_code == 404:
            raise ApiError(404, "SPACE_NOT_FOUND", "空间不存在")
        if response.status_code in (401, 403):
            raise ApiError(response.status_code, "FORBIDDEN", "没有访问权限")
        if response.status_code >= 500:
            raise ApiError(503, "DEPENDENCY_UNAVAILABLE", "主数据服务不可用")
        if response.status_code != 200:
            raise ApiError(502, "UPSTREAM_ERROR", "主数据服务返回异常")
        return response.json()


@lru_cache
def get_d_client() -> DClient:
    return DClient()
