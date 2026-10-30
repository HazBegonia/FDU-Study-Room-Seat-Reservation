from tests.helpers import auth


def test_health(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["service"] == "m1-seat-booking"


def test_spaces_require_auth(client):
    response = client.get("/api/v1/spaces")

    assert response.status_code == 401
    assert response.json()["code"] == "AUTH_REQUIRED"


def test_spaces_with_auth(client):
    response = client.get("/api/v1/spaces", headers=auth("student-token"))

    assert response.status_code == 200
    assert response.json()["total"] == 2
