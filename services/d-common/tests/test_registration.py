import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from starlette.requests import Request

from app.audit.models import AuditEvent
from app.identity.models import RegistrationRequest, User
from app.identity.router import _client_ip
from app.shared.errors import ApiError
from app.shared.security import hash_password
from tests.conftest import login


def _request(peer: str, headers: dict[str, str]) -> Request:
    raw_headers = [(key.lower().encode(), value.encode()) for key, value in headers.items()]
    return Request(
        {
            "type": "http",
            "http_version": "1.1",
            "method": "POST",
            "path": "/",
            "query_string": b"",
            "headers": raw_headers,
            "client": (peer, 1234),
        }
    )


def _payload(username: str = "newstudent", password: str = "Study2026") -> dict:
    return {
        "username": username,
        "password": password,
        "display_name": "新同学",
        "department_id": 1,
    }


def _submit(client, username: str = "newstudent", password: str = "Study2026"):
    return client.post("/api/v1/auth/register", json=_payload(username, password))


def test_client_ip_uses_forwarded_address_only_from_trusted_proxy():
    trusted = _request(
        "172.18.0.2",
        {"X-Real-IP": "203.0.113.9", "X-Forwarded-For": "198.51.100.7"},
    )
    forwarded_only = _request(
        "172.18.0.2",
        {"X-Forwarded-For": "198.51.100.7, 203.0.113.10"},
    )
    untrusted = _request(
        "198.51.100.5",
        {"X-Real-IP": "203.0.113.99", "X-Forwarded-For": "203.0.113.98"},
    )

    assert _client_ip(trusted) == "203.0.113.9"
    assert _client_ip(forwarded_only) == "203.0.113.10"
    assert _client_ip(untrusted) == "198.51.100.5"


def test_registration_options_are_public(client):
    response = client.get("/api/v1/auth/registration-options")

    assert response.status_code == 200
    body = response.json()
    departments = body["departments"]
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
    assert body["password_min_length"] == 8


def test_register_creates_pending_request_and_blocks_login(client):
    response = _submit(client)

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "PENDING"
    assert body["request_id"] > 0

    denied = client.post(
        "/api/v1/auth/login",
        json={"username": "newstudent", "password": "Study2026"},
    )
    assert denied.status_code == 401

    token = login(client, "admin")
    listed = client.get(
        "/api/v1/registrations",
        headers={"Authorization": f"Bearer {token}"},
        params={"status": "PENDING"},
    )
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    item = listed.json()["items"][0]
    assert item["username"] == "newstudent"
    assert item["department_name"] == "中国语言文学系"
    assert "password" not in item


def test_register_rejects_duplicate_account_and_pending_request(client):
    existing = _submit(client, username="student1")
    first = _submit(client)
    pending = _submit(client)

    assert existing.status_code == 409
    assert existing.json()["code"] == "REGISTRATION_UNAVAILABLE"
    assert first.status_code == 201
    assert pending.status_code == 409
    assert pending.json()["code"] == "REGISTRATION_PENDING"


def test_register_validates_password_and_department(client):
    weak = _submit(client, password="abcdefgh")
    missing_department = client.post(
        "/api/v1/auth/register",
        json={
            "username": "anotherstudent",
            "password": "Study2026",
            "display_name": "另一位同学",
            "department_id": 999,
        },
    )

    assert weak.status_code == 422
    assert weak.json()["code"] == "VALIDATION_ERROR"
    error = weak.json()["details"]["errors"][0]
    assert "input" not in error
    assert error["loc"] == ["body", "password"]
    assert "abcdefgh" not in weak.text
    assert missing_department.status_code == 422
    assert missing_department.json()["code"] == "DEPARTMENT_NOT_FOUND"


def test_registration_rate_limit_blocks_repeated_submissions(client):
    statuses = [_submit(client).status_code for _ in range(4)]

    assert statuses[:3] == [201, 409, 409]
    assert statuses[3] == 429


def test_admin_approves_registration_and_student_can_login(client):
    submitted = _submit(client).json()
    token = login(client, "admin")
    approved = client.post(
        f"/api/v1/registrations/{submitted['request_id']}/approve",
        headers={"Authorization": f"Bearer {token}"},
        json={"note": "院系信息核对无误"},
    )

    assert approved.status_code == 200
    user = approved.json()
    assert user["username"] == "newstudent"
    assert user["status"] == "ENABLED"
    assert [role["code"] for role in user["roles"]] == ["student"]

    student_token = login(client, "newstudent", "Study2026")
    assert student_token

    again = client.post(
        f"/api/v1/registrations/{submitted['request_id']}/approve",
        headers={"Authorization": f"Bearer {token}"},
        json={},
    )
    assert again.status_code == 409
    assert again.json()["code"] == "REGISTRATION_DECIDED"


def test_admin_rejects_registration_with_reason(client):
    submitted = _submit(client).json()
    token = login(client, "admin")
    rejected = client.post(
        f"/api/v1/registrations/{submitted['request_id']}/reject",
        headers={"Authorization": f"Bearer {token}"},
        json={"reason": "院系信息不完整"},
    )

    assert rejected.status_code == 200
    assert rejected.json()["status"] == "REJECTED"
    assert rejected.json()["review_note"] == "院系信息不完整"

    denied = client.post(
        "/api/v1/auth/login",
        json={"username": "newstudent", "password": "Study2026"},
    )
    assert denied.status_code == 401


def test_registration_review_requires_user_manage_permission(client):
    submitted = _submit(client).json()
    token = login(client, "student1")
    headers = {"Authorization": f"Bearer {token}"}

    listed = client.get("/api/v1/registrations", headers=headers)
    approved = client.post(
        f"/api/v1/registrations/{submitted['request_id']}/approve",
        headers=headers,
        json={},
    )
    rejected = client.post(
        f"/api/v1/registrations/{submitted['request_id']}/reject",
        headers=headers,
        json={"reason": "无权限"},
    )

    assert listed.status_code == 403
    assert approved.status_code == 403
    assert rejected.status_code == 403


def test_registration_submission_rolls_back_when_audit_fails(client, db, monkeypatch):
    def fail_audit(*_args, **_kwargs):
        raise ApiError(503, "AUDIT_UNAVAILABLE", "审计服务不可用")

    monkeypatch.setattr("app.identity.service.record_event", fail_audit)
    response = _submit(client)
    db.rollback()

    assert response.status_code == 503
    assert db.scalar(select(RegistrationRequest.id)) is None


def test_registration_approval_rolls_back_when_audit_fails(client, db, monkeypatch):
    submitted = _submit(client).json()
    token = login(client, "admin")

    def fail_audit(*_args, **_kwargs):
        raise ApiError(503, "AUDIT_UNAVAILABLE", "审计服务不可用")

    monkeypatch.setattr("app.identity.service.record_event", fail_audit)
    response = client.post(
        f"/api/v1/registrations/{submitted['request_id']}/approve",
        headers={"Authorization": f"Bearer {token}"},
        json={},
    )
    db.rollback()

    assert response.status_code == 503
    assert db.scalar(select(User.id).where(User.username == "newstudent")) is None
    request = db.get(RegistrationRequest, submitted["request_id"])
    assert request is not None
    assert request.status == "PENDING"


def test_registration_submit_and_approval_write_audit_events(client, db):
    submitted = _submit(client).json()
    token = login(client, "admin")
    approved = client.post(
        f"/api/v1/registrations/{submitted['request_id']}/approve",
        headers={"Authorization": f"Bearer {token}"},
        json={},
    )

    assert approved.status_code == 200
    actions = set(
        db.scalars(
            select(AuditEvent.action).where(
                AuditEvent.action.in_(
                    ["d.registration.submit", "d.registration.approve"]
                )
            )
        ).all()
    )
    assert actions == {"d.registration.submit", "d.registration.approve"}


def test_rejected_username_can_submit_again(client):
    submitted = _submit(client).json()
    token = login(client, "admin")
    rejected = client.post(
        f"/api/v1/registrations/{submitted['request_id']}/reject",
        headers={"Authorization": f"Bearer {token}"},
        json={"reason": "资料不完整"},
    )
    again = _submit(client)

    assert rejected.status_code == 200
    assert again.status_code == 201


def test_pending_username_is_unique_in_database(db):
    first = RegistrationRequest(
        username="duplicate",
        password_hash=hash_password("Study2026"),
        display_name="第一位",
        department_id=1,
        status="PENDING",
    )
    db.add(first)
    db.commit()

    second = RegistrationRequest(
        username="duplicate",
        password_hash=hash_password("Study2026"),
        display_name="第二位",
        department_id=1,
        status="PENDING",
    )
    db.add(second)
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()

    first.status = "REJECTED"
    db.commit()
    third = RegistrationRequest(
        username="duplicate",
        password_hash=hash_password("Study2026"),
        display_name="第三位",
        department_id=1,
        status="PENDING",
    )
    db.add(third)
    db.commit()
    assert db.scalar(select(RegistrationRequest.id)) is not None