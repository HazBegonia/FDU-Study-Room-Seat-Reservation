from functools import lru_cache
from typing import Any

import httpx

from app.shared.config import Settings, get_settings
from app.shared.errors import ApiError


class DClient:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._client = httpx.Client(base_url=self.settings.d_base_url, timeout=5.0)

    def close(self) -> None:
        self._client.close()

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

    def _get(
        self,
        path: str,
        token: str,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        try:
            response = self._client.get(
                path,
                params=params,
                headers={"Authorization": f"Bearer {token}"},
            )
        except httpx.HTTPError as exc:
            raise ApiError(503, "DEPENDENCY_UNAVAILABLE", "主数据服务不可用") from exc
        if response.status_code == 404:
            raise ApiError(404, "NOT_FOUND", "资源不存在")
        if response.status_code in (401, 403):
            raise ApiError(response.status_code, "FORBIDDEN", "没有访问权限")
        if response.status_code >= 500:
            raise ApiError(503, "DEPENDENCY_UNAVAILABLE", "主数据服务不可用")
        if response.status_code != 200:
            raise ApiError(502, "UPSTREAM_ERROR", "主数据服务返回异常")
        return response.json()

    def list_spaces(
        self,
        token: str,
        department_id: int | None = None,
        category: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {}
        if department_id is not None:
            params["department_id"] = department_id
        if category is not None:
            params["category"] = category
        return self._get("/api/v1/spaces", token, params or None)

    def get_space(self, token: str, space_id: int) -> dict[str, Any]:
        return self._get(f"/api/v1/spaces/{space_id}", token)

    def list_seats(
        self,
        token: str,
        space_id: int,
        socket_type: str | None = None,
    ) -> dict[str, Any]:
        items: list[dict[str, Any]] = []
        page = 1
        while True:
            params: dict[str, Any] = {"page": page, "page_size": 100}
            if socket_type:
                params["socket_type"] = socket_type
            data = self._get(f"/api/v1/spaces/{space_id}/seats", token, params)
            page_items = data.get("items", [])
            items.extend(page_items)
            total = int(data.get("total", len(items)))
            if not page_items or len(items) >= total:
                break
            page += 1
        return {
            "items": items,
            "page": 1,
            "page_size": len(items) or 1,
            "total": len(items),
        }

    def get_seat(self, token: str, seat_id: int) -> dict[str, Any]:
        return self._get(f"/api/v1/seats/{seat_id}", token)

    def get_open_rules(self, token: str, space_id: int) -> dict[str, Any]:
        return self._get(f"/api/v1/spaces/{space_id}/open-rules", token)


@lru_cache
def get_d_client() -> DClient:
    return DClient()
