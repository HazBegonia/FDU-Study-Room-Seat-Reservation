def test_health(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["service"] == "m2-room-booking"


def test_applications_require_auth(client):
    response = client.get("/api/v1/applications/me")

    assert response.status_code == 401
    assert response.json()["code"] == "AUTH_REQUIRED"
