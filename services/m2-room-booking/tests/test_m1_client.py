import httpx

from app.m1_client import M1Client
from app.shared.config import Settings


def test_create_restriction_merges_service_and_idempotency_headers():
    settings = Settings(m1_base_url="http://test", m1_service_token="svc-token")
    client = M1Client(settings)
    captured: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured.update(request.headers)
        return httpx.Response(201, json={"id": 1})

    client._client = httpx.Client(
        base_url="http://test",
        transport=httpx.MockTransport(handler),
    )

    client.create_restriction({"source": "M2_ROOM"}, "key-1")

    assert captured["x-service-token"] == "svc-token"
    assert captured["idempotency-key"] == "key-1"
