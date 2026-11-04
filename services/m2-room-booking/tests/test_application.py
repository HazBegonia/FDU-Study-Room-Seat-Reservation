from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.application.models import ApprovalFlow, ApprovalStep, RoomApplication
from app.application.service import process_expired
from tests.helpers import application_payload, auth, future_slot


def _create(client, token: str = "student-token", **kwargs):
    response = client.post(
        "/api/v1/applications",
        headers=auth(token),
        json=application_payload(**kwargs),
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_create_application_starts_single_level_flow(client):
    application = _create(client)

    assert application["status"] == "PENDING"
    assert application["current_step"] == 1
    assert len(application["steps"]) == 1


def test_non_hour_application_is_rejected(client):
    start, end = future_slot()
    start = start + timedelta(minutes=30)

    response = client.post(
        "/api/v1/applications",
        headers=auth("student-token"),
        json={
            "space_id": 1,
            "start_at": start.isoformat(),
            "end_at": end.isoformat(),
            "purpose": "小组讨论",
        },
    )

    assert response.status_code == 422
    assert response.json()["code"] == "TIME_RANGE_INVALID"


def test_unavailable_space_is_rejected(client, fake_m1):
    fake_m1.available = False

    response = client.post(
        "/api/v1/applications",
        headers=auth("student-token"),
        json=application_payload(),
    )

    assert response.status_code == 409
    assert response.json()["code"] == "SPACE_UNAVAILABLE"


def test_single_approval_writes_back_to_m1(client, fake_m1):
    application = _create(client)

    approval = client.post(
        f"/api/v1/applications/{application['id']}/approve",
        headers=auth("room-admin-token"),
        json={"comment": "通过"},
    )

    assert approval.status_code == 200
    assert approval.json()["status"] == "APPROVED"
    assert len(fake_m1.created) == 1
    assert fake_m1.created[0]["payload"]["source"] == "M2_ROOM"
    assert fake_m1.created[0]["payload"]["scope_id"] == 1


def test_custom_multi_level_flow(client, db):
    db.add(ApprovalFlow(space_id=1, steps=["room_admin", "room_admin"]))
    db.commit()
    application = _create(client)

    first = client.post(
        f"/api/v1/applications/{application['id']}/approve",
        headers=auth("room-admin-token"),
        json={},
    )
    second = client.post(
        f"/api/v1/applications/{application['id']}/approve",
        headers=auth("room-admin-token"),
        json={},
    )

    assert len(application["steps"]) == 2
    assert first.json()["status"] == "PENDING"
    assert first.json()["current_step"] == 2
    assert second.json()["status"] == "APPROVED"


def test_approval_notifies_applicant_and_writes_audit(client, fake_notification, fake_audit):
    application = _create(client)

    client.post(
        f"/api/v1/applications/{application['id']}/approve",
        headers=auth("room-admin-token"),
        json={"comment": "通过"},
    )

    assert fake_notification.sent[0]["type"] == "APPLICATION_RESULT"
    assert fake_notification.sent[0]["event_id"].endswith("-approved")
    assert any(
        event["action"] == "m2.application.approve" for event in fake_audit.events
    )


def test_rejection_notifies_applicant(client, fake_notification):
    application = _create(client)

    client.post(
        f"/api/v1/applications/{application['id']}/reject",
        headers=auth("room-admin-token"),
        json={"comment": "驳回"},
    )

    assert fake_notification.sent[0]["event_id"].endswith("-rejected")


def test_expired_application_notifies_applicant(client, db, fake_notification, fake_audit):
    application = _create(client)
    step = db.scalar(
        select(ApprovalStep).where(
            ApprovalStep.application_id == application["id"],
            ApprovalStep.step_no == 1,
        )
    )
    assert step is not None
    step.deadline_at = datetime.now(UTC).replace(tzinfo=None) - timedelta(hours=1)
    db.commit()

    count = process_expired(db, notification=fake_notification, audit=fake_audit)

    assert count == 1
    assert fake_notification.sent[0]["event_id"].endswith("-expired")
    assert any(event["action"] == "m2.application.expire" for event in fake_audit.events)


def test_room_admin_can_list_reviewed_applications(client):
    application = _create(client)
    client.post(
        f"/api/v1/applications/{application['id']}/approve",
        headers=auth("room-admin-token"),
        json={"comment": "通过"},
    )

    reviewed = client.get(
        "/api/v1/applications/reviewed",
        headers=auth("room-admin-token"),
    )
    other_admin = client.get(
        "/api/v1/applications/reviewed",
        headers=auth("admin-token"),
    )
    student = client.get(
        "/api/v1/applications/reviewed",
        headers=auth("student-token"),
    )

    assert reviewed.status_code == 200
    assert reviewed.json()["total"] == 1
    assert reviewed.json()["items"][0]["id"] == application["id"]
    assert other_admin.json()["total"] == 0
    assert student.status_code == 403


def test_room_admin_can_approve_any_space(client):
    application = _create(client, space_id=2)
    pending = client.get(
        "/api/v1/applications/pending",
        headers=auth("room-admin-token"),
    )

    response = client.post(
        f"/api/v1/applications/{application['id']}/approve",
        headers=auth("room-admin-token"),
        json={},
    )

    assert pending.json()["total"] == 1
    assert response.status_code == 200
    assert response.json()["status"] == "APPROVED"


def test_admin_can_configure_multi_level_flow(client):
    response = client.put(
        "/api/v1/approval-flows",
        headers=auth("admin-token"),
        json={"space_id": 1, "steps": ["room_admin", "room_admin"]},
    )

    assert response.status_code == 200
    assert response.json()["steps"] == ["room_admin", "room_admin"]

    application = _create(client)
    assert len(application["steps"]) == 2


def test_room_admin_cannot_configure_flow(client):
    response = client.put(
        "/api/v1/approval-flows",
        headers=auth("room-admin-token"),
        json={"space_id": 1, "steps": ["room_admin"]},
    )

    assert response.status_code == 403


def test_self_approval_is_rejected(client):
    application = _create(client, token="room-admin-token")

    response = client.post(
        f"/api/v1/applications/{application['id']}/approve",
        headers=auth("room-admin-token"),
        json={},
    )

    assert response.status_code == 403
    assert response.json()["code"] == "SELF_APPROVAL_FORBIDDEN"


def test_student_cannot_approve(client):
    application = _create(client)

    response = client.post(
        f"/api/v1/applications/{application['id']}/approve",
        headers=auth("student-token"),
        json={},
    )

    assert response.status_code == 403


def test_reject_does_not_write_back(client, fake_m1):
    application = _create(client)

    response = client.post(
        f"/api/v1/applications/{application['id']}/reject",
        headers=auth("room-admin-token"),
        json={"comment": "时段冲突"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "REJECTED"
    assert fake_m1.created == []


def test_cancel_pending_application(client):
    application = _create(client)

    response = client.post(
        f"/api/v1/applications/{application['id']}/cancel",
        headers=auth("student-token"),
    )

    assert response.status_code == 200
    assert response.json()["status"] == "CANCELLED"


def test_applicant_cannot_cancel_approved_application(client):
    application = _create(client)
    approved = client.post(
        f"/api/v1/applications/{application['id']}/approve",
        headers=auth("room-admin-token"),
        json={},
    )
    assert approved.status_code == 200

    response = client.post(
        f"/api/v1/applications/{application['id']}/cancel",
        headers=auth("student-token"),
    )

    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"


def test_room_admin_can_cancel_approved_application(client, fake_m1):
    application = _create(client)
    approved = client.post(
        f"/api/v1/applications/{application['id']}/approve",
        headers=auth("room-admin-token"),
        json={},
    )
    assert approved.status_code == 200

    response = client.post(
        f"/api/v1/applications/{application['id']}/cancel",
        headers=auth("room-admin-token"),
    )

    assert response.status_code == 200
    assert response.json()["status"] == "CANCELLED"
    assert ("M2_ROOM", str(application["id"])) in fake_m1.released


def test_final_approval_rechecks_availability(client, fake_m1):
    application = _create(client)
    fake_m1.available = False

    response = client.post(
        f"/api/v1/applications/{application['id']}/approve",
        headers=auth("room-admin-token"),
        json={},
    )
    current = client.get(
        f"/api/v1/applications/{application['id']}",
        headers=auth("student-token"),
    ).json()

    assert response.status_code == 409
    assert response.json()["code"] == "SPACE_UNAVAILABLE"
    assert current["status"] == "PENDING"
    assert current["current_step"] == 1
    assert fake_m1.created == []


def test_m1_failure_keeps_application_pending(client, fake_m1):
    application = _create(client)
    fake_m1.fail = True

    response = client.post(
        f"/api/v1/applications/{application['id']}/approve",
        headers=auth("room-admin-token"),
        json={},
    )
    current = client.get(
        f"/api/v1/applications/{application['id']}",
        headers=auth("student-token"),
    ).json()

    assert response.status_code == 503
    assert current["status"] == "PENDING"
    assert current["current_step"] == 1


def test_expired_application_is_marked(client, db):
    application = _create(client)
    row = db.scalar(select(RoomApplication).where(RoomApplication.id == application["id"]))
    step = db.scalar(
        select(ApprovalStep).where(
            ApprovalStep.application_id == application["id"],
            ApprovalStep.step_no == 1,
        )
    )
    assert row is not None and step is not None
    step.deadline_at = datetime.now(UTC).replace(tzinfo=None) - timedelta(hours=1)
    db.commit()

    count = process_expired(db)

    db.refresh(row)
    assert count == 1
    assert row.status == "EXPIRED"


def test_pending_list_only_for_approvers(client):
    _create(client)

    room_admin = client.get(
        "/api/v1/applications/pending",
        headers=auth("room-admin-token"),
    )
    student = client.get(
        "/api/v1/applications/pending",
        headers=auth("student-token"),
    )

    assert room_admin.status_code == 200
    assert room_admin.json()["total"] == 1
    assert student.status_code == 403


def test_operations_admin_can_list_all_applications(client):
    _create(client)

    response = client.get(
        "/api/v1/applications",
        headers=auth("ops-token"),
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1


def test_student_cannot_list_all_applications(client):
    response = client.get(
        "/api/v1/applications",
        headers=auth("student-token"),
    )

    assert response.status_code == 403


def test_other_user_cannot_view_application(client):
    application = _create(client)

    response = client.get(
        f"/api/v1/applications/{application['id']}",
        headers=auth("other-token"),
    )

    assert response.status_code == 403
