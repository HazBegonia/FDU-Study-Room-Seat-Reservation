from functools import lru_cache
from typing import Any

import httpx

from app.shared.config import Settings, get_settings
from app.shared.errors import ApiError


class NotificationClient:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._client = httpx.Client(base_url=self.settings.d_base_url, timeout=5.0)

    def send(self, payload: dict[str, Any]) -> dict[str, Any]:
        try:
            response = self._client.post(
                "/internal/v1/notifications",
                json=payload,
                headers={"X-Service-Token": self.settings.d_service_token},
            )
        except httpx.HTTPError as exc:
            raise ApiError(503, "DEPENDENCY_UNAVAILABLE", "通知服务不可用") from exc
        if response.status_code >= 500:
            raise ApiError(503, "DEPENDENCY_UNAVAILABLE", "通知服务不可用")
        if response.status_code >= 400:
            raise ApiError(502, "NOTIFICATION_REJECTED", "通知服务拒绝了请求")
        return response.json()


@lru_cache
def get_notification_client() -> NotificationClient:
    return NotificationClient()
