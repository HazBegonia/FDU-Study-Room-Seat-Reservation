from datetime import timedelta

from sqlalchemy import select

from app.order.models import RepairEvent, RepairOrder
from app.order.service import process_escalations
from app.shared.time import now_utc
from tests.helpers import auth, order_payload


def _create(client, token: str = "student-token"):
    response = client.post("/api/v1/orders", headers=auth(token), json=order_payload())
    assert response.status_code == 201, response.text
    return response.json()


def _assign(client, order_id: int, assignee_id: int = 2):
    response = client.post(
        f"/api/v1/orders/{order_id}/assign",
        headers=auth("admin-token"),
        json={"assignee_id": assignee_id},
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_create_order(client, fake_audit):
    order = _create(client)

    assert order["status"] == "REPORTED"
    assert order["events"][0]["event_type"] == "CREATED"
    assert any(event["action"] == "m3.order.create" for event in fake_audit.events)


def test_assign_order_notifies_assignee(client, fake_notification):
    order = _create(client)

    assigned = _assign(client, order["id"])

    assert assigned["status"] == "ASSIGNED"
    assert assigned["assignee_id"] == 2
    assert fake_notification.sent[0]["recipient_id"] == 2


def test_staff_cannot_assign(client):
    order = _create(client)

    response = client.post(
        f"/api/v1/orders/{order['id']}/assign",
        headers=auth("staff-token"),
        json={"assignee_id": 2},
    )

    assert response.status_code == 403


def test_start_order_writes_back_to_m1(client, fake_m1):
    order = _create(client)
    _assign(client, order["id"])

    started = client.post(
        f"/api/v1/orders/{order['id']}/start",
        headers=auth("staff-token"),
    )

    assert started.status_code == 200
    assert started.json()["status"] == "IN_PROGRESS"
    assert fake_m1.created[0]["payload"]["source"] == "M3_REPAIR"
    assert fake_m1.created[0]["payload"]["scope_id"] == 1


def test_non_assignee_cannot_start(client):
    order = _create(client)
    _assign(client, order["id"])

    response = client.post(
        f"/api/v1/orders/{order['id']}/start",
        headers=auth("staff2-token"),
    )

    assert response.status_code == 403


def test_admin_cannot_start_or_complete_repair(client):
    order = _create(client)
    _assign(client, order["id"])

    admin_start = client.post(
        f"/api/v1/orders/{order['id']}/start",
        headers=auth("admin-token"),
    )
    assert admin_start.status_code == 403

    client.post(f"/api/v1/orders/{order['id']}/start", headers=auth("staff-token"))
    admin_complete = client.post(
        f"/api/v1/orders/{order['id']}/complete",
        headers=auth("admin-token"),
        json={},
    )
    assert admin_complete.status_code == 403


def test_start_blocked_by_active_booking(client, fake_m1):
    order = _create(client)
    _assign(client, order["id"])
    fake_m1.active_bookings_result = [{"id": 99}]

    response = client.post(
        f"/api/v1/orders/{order['id']}/start",
        headers=auth("staff-token"),
    )
    current = client.get(
        f"/api/v1/orders/{order['id']}",
        headers=auth("student-token"),
    ).json()

    assert response.status_code == 409
    assert response.json()["code"] == "SPACE_HAS_BOOKINGS"
    assert current["status"] == "ASSIGNED"
    assert fake_m1.created == []


def test_start_failure_keeps_order_assigned(client, fake_m1):
    order = _create(client)
    _assign(client, order["id"])
    fake_m1.fail_start = True

    response = client.post(
        f"/api/v1/orders/{order['id']}/start",
        headers=auth("staff-token"),
    )
    current = client.get(
        f"/api/v1/orders/{order['id']}",
        headers=auth("student-token"),
    ).json()

    assert response.status_code == 503
    assert current["status"] == "ASSIGNED"


def test_complete_accept_and_rate(client, fake_m1, fake_notification):
    order = _create(client)
    _assign(client, order["id"])
    client.post(f"/api/v1/orders/{order['id']}/start", headers=auth("staff-token"))

    completed = client.post(
        f"/api/v1/orders/{order['id']}/complete",
        headers=auth("staff-token"),
        json={"note": "已更换插座"},
    )
    accepted = client.post(
        f"/api/v1/orders/{order['id']}/accept",
        headers=auth("student-token"),
        json={"comment": "已修复"},
    )
    rated = client.post(
        f"/api/v1/orders/{order['id']}/rate",
        headers=auth("student-token"),
        json={"score": 5, "comment": "处理及时"},
    )

    assert completed.status_code == 200
    assert completed.json()["status"] == "COMPLETED"
    assert accepted.status_code == 200
    assert accepted.json()["status"] == "ACCEPTED"
    assert rated.status_code == 200
    assert rated.json()["score"] == 5
    assert fake_m1.released == [("M3_REPAIR", str(order["id"]))]
    assert len(fake_notification.sent) >= 3


def test_super_admin_can_accept_completed_order(client):
    order = _create(client)
    _assign(client, order["id"])
    client.post(f"/api/v1/orders/{order['id']}/start", headers=auth("staff-token"))
    client.post(f"/api/v1/orders/{order['id']}/complete", headers=auth("staff-token"), json={})

    response = client.post(
        f"/api/v1/orders/{order['id']}/accept",
        headers=auth("admin-token"),
        json={"comment": "管理员验收"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "ACCEPTED"


def test_duplicate_rating_is_rejected(client):
    order = _create(client)
    _assign(client, order["id"])
    client.post(f"/api/v1/orders/{order['id']}/start", headers=auth("staff-token"))
    client.post(f"/api/v1/orders/{order['id']}/complete", headers=auth("staff-token"), json={})
    client.post(f"/api/v1/orders/{order['id']}/accept", headers=auth("student-token"), json={})
    client.post(
        f"/api/v1/orders/{order['id']}/rate",
        headers=auth("student-token"),
        json={"score": 4},
    )

    response = client.post(
        f"/api/v1/orders/{order['id']}/rate",
        headers=auth("student-token"),
        json={"score": 5},
    )

    assert response.status_code == 409
    assert response.json()["code"] == "ALREADY_RATED"


def test_cancel_reported_order(client):
    order = _create(client)

    response = client.post(
        f"/api/v1/orders/{order['id']}/cancel",
        headers=auth("student-token"),
    )

    assert response.status_code == 200
    assert response.json()["status"] == "CANCELLED"


def test_admin_cancel_in_progress_releases_restriction(client, fake_m1):
    order = _create(client)
    _assign(client, order["id"])
    client.post(f"/api/v1/orders/{order['id']}/start", headers=auth("staff-token"))

    response = client.post(
        f"/api/v1/orders/{order['id']}/cancel",
        headers=auth("admin-token"),
    )

    assert response.status_code == 200
    assert response.json()["status"] == "CANCELLED"
    assert fake_m1.released == [("M3_REPAIR", str(order["id"]))]


def test_list_all_requires_permission(client):
    _create(client)

    staff = client.get("/api/v1/orders", headers=auth("staff-token"))
    student = client.get("/api/v1/orders", headers=auth("student-token"))

    assert staff.status_code == 200
    assert staff.json()["total"] == 1
    assert student.status_code == 403


def test_escalation_notifies_super_admin(client, db, fake_d, fake_notification):
    order = _create(client)
    row = db.scalar(select(RepairOrder).where(RepairOrder.id == order["id"]))
    assert row is not None
    row.created_at = now_utc() - timedelta(hours=48)
    db.commit()

    count = process_escalations(
        db,
        notification=fake_notification,
        d_client=fake_d,
    )

    db.refresh(row)
    event_types = [event.event_type for event in row.events]
    assert count == 1
    assert "ESCALATED" in event_types
    assert fake_notification.sent[0]["type"] == "REPAIR_UPDATE"
    assert fake_notification.sent[0]["recipient_id"] == 3


def test_escalation_is_per_stage(client, db, fake_d, fake_notification):
    order = _create(client)
    row = db.scalar(select(RepairOrder).where(RepairOrder.id == order["id"]))
    assert row is not None

    row.created_at = now_utc() - timedelta(hours=48)
    db.commit()
    assert process_escalations(db, notification=fake_notification, d_client=fake_d) == 1
    assert process_escalations(db, notification=fake_notification, d_client=fake_d) == 0

    _assign(client, order["id"])
    db.refresh(row)
    row.assigned_at = now_utc() - timedelta(hours=49)
    db.commit()
    assert process_escalations(db, notification=fake_notification, d_client=fake_d) == 1
    assert process_escalations(db, notification=fake_notification, d_client=fake_d) == 0

    started = client.post(
        f"/api/v1/orders/{order['id']}/start",
        headers=auth("staff-token"),
    )
    assert started.status_code == 200
    db.refresh(row)
    row.started_at = now_utc() - timedelta(hours=49)
    db.commit()
    assert process_escalations(db, notification=fake_notification, d_client=fake_d) == 1
    assert process_escalations(db, notification=fake_notification, d_client=fake_d) == 0

    notes = sorted(
        event.note
        for event in db.scalars(
            select(RepairEvent).where(RepairEvent.order_id == order["id"])
        ).all()
        if event.event_type == "ESCALATED"
    )
    admin_notifications = [
        item for item in fake_notification.sent if item["recipient_id"] == 3
    ]
    assert notes == [
        "超时未处理:ASSIGNED",
        "超时未处理:IN_PROGRESS",
        "超时未处理:REPORTED",
    ]
    assert len(admin_notifications) == 3
    assert len({item["event_id"] for item in admin_notifications}) == 3


def test_other_student_cannot_accept(client):
    order = _create(client)
    _assign(client, order["id"])
    client.post(f"/api/v1/orders/{order['id']}/start", headers=auth("staff-token"))
    client.post(f"/api/v1/orders/{order['id']}/complete", headers=auth("staff-token"), json={})

    response = client.post(
        f"/api/v1/orders/{order['id']}/accept",
        headers=auth("other-student-token"),
        json={},
    )

    assert response.status_code == 403
