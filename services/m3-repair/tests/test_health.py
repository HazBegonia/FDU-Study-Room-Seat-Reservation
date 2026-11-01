def test_health(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["service"] == "m3-repair"


def test_orders_require_auth(client):
    response = client.get("/api/v1/orders/me")

    assert response.status_code == 401
    assert response.json()["code"] == "AUTH_REQUIRED"
