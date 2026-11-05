from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.audit_client import get_audit_client
from app.d_client import get_d_client
from app.main import app
from app.shared.db import Base, get_db

STUDENT_PERMISSIONS = ["m1.booking.create", "m1.booking.read_self"]
ROOM_ADMIN_PERMISSIONS = [
    "m1.booking.create",
    "m1.booking.read_self",
    "m1.booking.read_all",
    "m1.seat.manage",
    "m1.checkin.scan",
    "m1.stats.read",
]

SPACES = [
    {
        "id": 1,
        "code": "LIB-3F-01",
        "name": "图书馆三楼自习室",
        "department_id": None,
        "category": "public",
        "status": "ENABLED",
    },
    {
        "id": 2,
        "code": "CS-101",
        "name": "计算机学院 101",
        "department_id": 1,
        "category": "department",
        "status": "ENABLED",
    },
]

SEATS = {
    1: [
        {"id": 101, "space_id": 1, "code": "A-01", "socket_types": ["fixed"], "status": "ENABLED"},
        {"id": 102, "space_id": 1, "code": "A-02", "socket_types": ["rail"], "status": "ENABLED"},
        {"id": 103, "space_id": 1, "code": "A-03", "socket_types": [], "status": "ENABLED"},
    ],
    2: [
        {"id": 201, "space_id": 2, "code": "B-01", "socket_types": ["fixed"], "status": "ENABLED"},
    ],
}

RULES = {
    1: {
        "space_id": 1,
        "timezone": "Asia/Shanghai",
        "rules": [
            {"weekday": weekday, "open_time": "08:00", "close_time": "22:00"}
            for weekday in range(1, 8)
        ],
        "exceptions": [],
    },
    2: {
        "space_id": 2,
        "timezone": "Asia/Shanghai",
        "rules": [
            {"weekday": weekday, "open_time": "08:00", "close_time": "22:00"}
            for weekday in range(1, 8)
        ],
        "exceptions": [],
    },
}

USERS = {
    "student-token": {
        "valid": True,
        "user_id": 1,
        "department_id": 1,
        "roles": ["student"],
        "permissions": STUDENT_PERMISSIONS,
    },
    "other-token": {
        "valid": True,
        "user_id": 2,
        "department_id": 2,
        "roles": ["student"],
        "permissions": STUDENT_PERMISSIONS,
    },
    "room-admin-token": {
        "valid": True,
        "user_id": 3,
        "department_id": 1,
        "roles": ["room_admin"],
        "permissions": ROOM_ADMIN_PERMISSIONS,
    },
    "other-admin-token": {
        "valid": True,
        "user_id": 4,
        "department_id": 2,
        "roles": ["room_admin"],
        "permissions": ROOM_ADMIN_PERMISSIONS,
    },
}


class FakeDClient:
    def introspect(self, token: str) -> dict[str, Any]:
        return USERS.get(token, {"valid": False})

    def list_spaces(
        self,
        token: str,
        department_id: int | None = None,
        category: str | None = None,
    ) -> dict[str, Any]:
        items = [
            space
            for space in SPACES
            if (department_id is None or space["department_id"] == department_id)
            and (category is None or space["category"] == category)
        ]
        return {"items": items, "page": 1, "page_size": 20, "total": len(items)}

    def get_space(self, token: str, space_id: int) -> dict[str, Any]:
        return next(space for space in SPACES if space["id"] == space_id)

    def list_seats(
        self,
        token: str,
        space_id: int,
        socket_type: str | None = None,
    ) -> dict[str, Any]:
        if socket_type == "ordinary":
            items = [seat for seat in SEATS[space_id] if not seat["socket_types"]]
        else:
            items = [
                seat
                for seat in SEATS[space_id]
                if socket_type is None or socket_type in seat["socket_types"]
            ]
        return {"items": items, "page": 1, "page_size": 20, "total": len(items)}

    def get_seat(self, token: str, seat_id: int) -> dict[str, Any]:
        for seats in SEATS.values():
            for seat in seats:
                if seat["id"] == seat_id:
                    return seat
        raise AssertionError(f"unknown seat {seat_id}")

    def get_open_rules(self, token: str, space_id: int) -> dict[str, Any]:
        return RULES[space_id]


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
def client(db, fake_d, fake_audit):
    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_d_client] = lambda: fake_d
    app.dependency_overrides[get_audit_client] = lambda: fake_audit
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
