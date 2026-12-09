from tests.conftest import login


def test_login_me_and_logout(client):
    token = login(client, "admin")

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["username"] == "admin"
    assert me.json()["roles"][0]["code"] == "super_admin"

    logout = client.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert logout.status_code == 204

    after = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert after.status_code == 401


def test_login_with_wrong_password_is_rejected(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "wrong-password"},
    )

    assert response.status_code == 401
    assert response.json()["code"] == "AUTH_FAILED"


def test_me_requires_token(client):
    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401
    assert response.json()["code"] == "AUTH_REQUIRED"


def test_introspect_returns_permissions_for_service(client):
    token = login(client, "roomadmin1")

    response = client.post(
        "/internal/v1/auth/introspect",
        headers={"X-Service-Token": "dev-d-token"},
        json={"token": token},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["valid"] is True
    assert body["roles"] == ["room_admin"]
    assert "d.catalog.manage" in body["permissions"]
    assert "m2.application.approve" in body["permissions"]


def test_introspect_rejects_missing_service_token(client):
    response = client.post(
        "/internal/v1/auth/introspect",
        json={"token": "anything"},
    )

    assert response.status_code == 401
    assert response.json()["code"] == "SERVICE_UNAUTHORIZED"


def test_internal_list_users_by_role(client):
    response = client.get(
        "/internal/v1/users",
        headers={"X-Service-Token": "dev-d-token"},
        params={"role": "super_admin"},
    )
    forbidden = client.get(
        "/internal/v1/users",
        params={"role": "super_admin"},
    )

    assert response.status_code == 200
    assert [user["username"] for user in response.json()] == ["admin"]
    assert forbidden.status_code == 401


def test_list_permissions_requires_role_manage(client):
    student_token = login(client, "student1")
    denied = client.get(
        "/api/v1/permissions",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    admin_token = login(client, "admin")
    response = client.get(
        "/api/v1/permissions",
        headers={"Authorization": f"Bearer {admin_token}"},
    )

    assert denied.status_code == 403
    assert response.status_code == 200
    codes = {item["code"] for item in response.json()}
    assert "m1.booking.create" in codes
    assert "d.role.manage" in codes


def test_list_departments_requires_auth_and_returns_seed(client):
    unauth = client.get("/api/v1/departments")
    token = login(client, "student1")
    response = client.get(
        "/api/v1/departments",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert unauth.status_code == 401
    assert response.status_code == 200
    departments = response.json()
    assert len(departments) == 47
    assert departments[0] == {
        "id": 1,
        "code": "CHINESE",
        "name": "中国语言文学系",
    }
    assert any(
        item["code"] == "AI" and item["name"] == "计算与智能创新学院"
        for item in departments
    )


def test_disabled_user_token_is_rejected(client):
    token = login(client, "admin")
    headers = {"Authorization": f"Bearer {token}"}
    me = client.get("/api/v1/auth/me", headers=headers).json()

    disabled = client.patch(
        f"/api/v1/users/{me['id']}",
        headers=headers,
        json={"status": "DISABLED"},
    )
    after = client.get("/api/v1/auth/me", headers=headers)
    introspect = client.post(
        "/internal/v1/auth/introspect",
        headers={"X-Service-Token": "dev-d-token"},
        json={"token": token},
    )

    assert disabled.status_code == 200
    assert after.status_code == 401
    assert introspect.json()["valid"] is False


def test_introspect_marks_invalid_token(client):
    response = client.post(
        "/internal/v1/auth/introspect",
        headers={"X-Service-Token": "dev-d-token"},
        json={"token": "not-a-real-token"},
    )

    assert response.status_code == 200
    assert response.json()["valid"] is False
