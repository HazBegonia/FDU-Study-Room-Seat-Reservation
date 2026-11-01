from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.audit_client import get_audit_client
from app.d_client import get_d_client
from app.m1_client import get_m1_client
from app.main import app
from app.notification_client import get_notification_client
from app.shared.db import Base, get_db
from app.shared.errors import ApiError

STUDENT_PERMISSIONS = [
    "m3.order.create",
    "m3.order.read_self",
    "m3.order.accept_self",
    "m3.order.rate",
]
STAFF_PERMISSIONS = [
    "m3.order.create",
    "m3.order.read_self",
    "m3.order.read_all",
    "m3.order.process",
    "m3.order.accept_self",
    "m3.order.rate",
]
ADMIN_PERMISSIONS = [
    "m3.order.create",
    "m3.order.read_self",
    "m3.order.read_all",
    "m3.order.assign",
    "m3.order.process",
    "m3.order.accept_self",
    "m3.order.accept_all",
    "m3.order.rate",
]

USERS = {
    "student-token": {
        "valid": True,
        "user_id": 1,
        "department_id": 1,
        "roles": ["student"],
        "permissions": STUDENT_PERMISSIONS,
    },
    "other-student-token": {
        "valid": True,
        "user_id": 4,
        "department_id": 1,
        "roles": ["student"],
        "permissions": STUDENT_PERMISSIONS,
    },
    "staff-token": {
        "valid": True,
        "user_id": 2,
        "department_id": 1,
        "roles": ["repair_staff"],
        "permissions": STAFF_PERMISSIONS,
    },
    "staff2-token": {
        "valid": True,
        "user_id": 5,
        "department_id": 1,
        "roles": ["repair_staff"],
        "permissions": STAFF_PERMISSIONS,
    },
    "admin-token": {
        "valid": True,
        "user_id": 3,
        "department_id": 1,
        "roles": ["super_admin"],
        "permissions": ADMIN_PERMISSIONS,
    },
}


class FakeDClient:
    def introspect(self, token: str) -> dict[str, Any]:
        return USERS.get(token, {"valid": False})

    def list_users_by_role(self, role_code: str) -> list[dict[str, Any]]:
        if role_code == "super_admin":
            return [{"id": 3, "username": "admin", "roles": [{"code": "super_admin"}]}]
        return []

    def get_space(self, token: str, space_id: int) -> dict[str, Any]:
        return {
            "id": space_id,
            "code": "LIB-3F-01",
            "name": "图书馆三楼",
            "department_id": None,
            "category": "public",
            "status": "ENABLED",
        }


class FakeM1Client:
    def __init__(self) -> None:
        self.fail_start = False
        self.active_bookings_result: list[dict[str, Any]] = []
        self.created: list[dict[str, Any]] = []
        self.released: list[tuple[str, str]] = []

    def active_bookings(self, space_id: int) -> list[dict[str, Any]]:
        return self.active_bookings_result

    def create_restriction(self, payload: dict[str, Any], idempotency_key: str) -> dict[str, Any]:
        if self.fail_start:
            raise ApiError(503, "DEPENDENCY_UNAVAILABLE", "座位服务不可用")
        self.created.append({"payload": payload, "key": idempotency_key})
        return {"id": len(self.created)}

    def release_restriction(self, source: str, source_ref: str) -> None:
        self.released.append((source, source_ref))


class FakeNotificationClient:
    def __init__(self) -> None:
        self.sent: list[dict[str, Any]] = []

    def send(self, payload: dict[str, Any]) -> dict[str, Any]:
        self.sent.append(payload)
        return {"id": len(self.sent)}


class FakeAuditClient:
    def __init__(self) -> None:
        self.events: list[dict[str, Any]] = []

    def send(self, payload: dict[str, Any]) -> dict[str, Any]:
        self.events.append(payload)
        return {"id": len(self.events)}


@pytest.fixture()
def fake_d() -> FakeDClient:
    return FakeDClient()


@pytest.fixture()
def fake_m1() -> FakeM1Client:
    return FakeM1Client()


@pytest.fixture()
def fake_notification() -> FakeNotificationClient:
    return FakeNotificationClient()


@pytest.fixture()
def fake_audit() -> FakeAuditClient:
    return FakeAuditClient()


@pytest.fixture()
def db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    testing_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    session = testing_session()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


@pytest.fixture()
def client(db, fake_d, fake_m1, fake_notification, fake_audit):
    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_d_client] = lambda: fake_d
    app.dependency_overrides[get_m1_client] = lambda: fake_m1
    app.dependency_overrides[get_notification_client] = lambda: fake_notification
    app.dependency_overrides[get_audit_client] = lambda: fake_audit
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
