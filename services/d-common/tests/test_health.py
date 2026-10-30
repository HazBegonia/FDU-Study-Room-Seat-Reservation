def test_health(client):
    response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "d-common"


def test_version(client):
    response = client.get("/version")

    assert response.status_code == 200
    assert response.json()["version"]
