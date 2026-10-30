from functools import lru_cache
from typing import Any

import httpx

from app.shared.config import Settings, get_settings
from app.shared.errors import ApiError


class M1Client:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._client = httpx.Client(base_url=self.settings.m1_base_url, timeout=5.0)

    def availability(
        self,
        space_id: int,
        start_at: str,
        end_at: str,
    ) -> dict[str, Any]:
        return self._request(
            "GET",
            f"/internal/v1/spaces/{space_id}/availability",
            params={"start_at": start_at, "end_at": end_at},
        )

    def create_restriction(
        self,
        payload: dict[str, Any],
        idempotency_key: str,
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            "/internal/v1/restrictions",
            json=payload,
            headers={"Idempotency-Key": idempotency_key},
        )

    def release_restriction(self, source: str, source_ref: str) -> None:
        self._request("DELETE", f"/internal/v1/restrictions/{source}/{source_ref}")

    def _request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        headers = {"X-Service-Token": self.settings.m1_service_token}
        headers.update(kwargs.pop("headers", {}))
        try:
            response = self._client.request(
                method,
                path,
                headers=headers,
                **kwargs,
            )
        except httpx.HTTPError as exc:
            raise ApiError(503, "DEPENDENCY_UNAVAILABLE", "座位服务不可用") from exc
        if response.status_code >= 500:
            raise ApiError(503, "DEPENDENCY_UNAVAILABLE", "座位服务不可用")
        if response.status_code >= 400:
            raise ApiError(502, "M1_REJECTED", "座位服务拒绝了请求")
        if response.status_code == 204:
            return {}
        return response.json()


@lru_cache
def get_m1_client() -> M1Client:
    return M1Client()
