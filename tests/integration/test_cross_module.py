import httpx

from helpers import (
    auth,
    availability,
    cancel_application,
    create_application,
    create_order,
    decide_application,
    future_slot,
    login,
    order_action,
    seat_state,
    user_id,
)
from stack import Stack


def test_m2_approval_blocks_seats_and_cancel_restores(stack: Stack):
    student = login(stack, "student1")
    room_admin = login(stack, "roomadmin1")
    start, end = future_slot(days=2, hour=10)

    assert availability(stack, 1, start, end)["available"] is True
    application = create_application(stack, student, 1, start, end)

    approved = decide_application(stack, room_admin, application["id"], "approve")
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "APPROVED"

    blocked = availability(stack, 1, start, end)
    assert blocked["available"] is False
    assert [item["source"] for item in blocked["active_restrictions"]] == ["M2_ROOM"]

    seats = httpx.get(
        f"{stack.m1_url}/api/v1/spaces/1/seats",
        headers=auth(student),
        params={"start_at": start, "end_at": end},
        timeout=10,
    )
    assert seats.status_code == 200
    assert seats.json()["total"] == 0

    forbidden = cancel_application(stack, student, application["id"])
    assert forbidden.status_code == 403
    cancelled = cancel_application(stack, room_admin, application["id"])
    assert cancelled.status_code == 200
    assert availability(stack, 1, start, end)["available"] is True


def test_m2_rejection_does_not_block_seats(stack: Stack):
    student = login(stack, "student1")
    room_admin = login(stack, "roomadmin1")
    start, end = future_slot(days=3, hour=10)

    application = create_application(stack, student, 1, start, end)
    rejected = decide_application(stack, room_admin, application["id"], "reject")

    assert rejected.status_code == 200
    assert rejected.json()["status"] == "REJECTED"
    current = availability(stack, 1, start, end)
    assert current["available"] is True
    assert current["active_restrictions"] == []


def test_m3_repair_down_and_accept_restores(stack: Stack):
    student = login(stack, "student1")
    admin = login(stack, "admin")
    repair = login(stack, "repair1")
    repair_id = user_id(stack, admin, "repair1")
    start, end = future_slot(days=4, hour=10)

    order = create_order(stack, student, 1, "集成测试：维修下架")
    assigned = order_action(
        stack,
        admin,
        order["id"],
        "assign",
        {"assignee_id": repair_id},
    )
    assert assigned.status_code == 200, assigned.text

    started = order_action(stack, repair, order["id"], "start")
    assert started.status_code == 200, started.text

    blocked = availability(stack, 1, start, end)
    assert blocked["available"] is False
    assert [item["source"] for item in blocked["active_restrictions"]] == ["M3_REPAIR"]

    completed = order_action(stack, repair, order["id"], "complete", {"note": "已修复"})
    assert completed.status_code == 200
    accepted = order_action(stack, student, order["id"], "accept", {"comment": "通过"})
    assert accepted.status_code == 200, accepted.text

    assert availability(stack, 1, start, end)["available"] is True


def test_two_repair_orders_release_independently(stack: Stack):
    student = login(stack, "student1")
    admin = login(stack, "admin")
    repair = login(stack, "repair1")
    repair_id = user_id(stack, admin, "repair1")
    start, end = future_slot(days=5, hour=10)

    orders = [
        create_order(stack, student, 1, "集成测试：工单 A"),
        create_order(stack, student, 1, "集成测试：工单 B"),
    ]
    for order in orders:
        assert order_action(
            stack, admin, order["id"], "assign", {"assignee_id": repair_id}
        ).status_code == 200
        assert order_action(stack, repair, order["id"], "start").status_code == 200

    both = availability(stack, 1, start, end)
    assert both["available"] is False
    assert len(both["active_restrictions"]) == 2

    for order in orders:
        assert order_action(
            stack, repair, order["id"], "complete", {"note": "已修复"}
        ).status_code == 200

    assert order_action(stack, student, orders[0]["id"], "accept", {}).status_code == 200
    remaining = availability(stack, 1, start, end)
    assert remaining["available"] is False
    assert len(remaining["active_restrictions"]) == 1

    assert order_action(stack, student, orders[1]["id"], "accept", {}).status_code == 200
    assert availability(stack, 1, start, end)["available"] is True


def test_repair_start_blocks_active_booking_and_traces_sources(stack: Stack):
    student = login(stack, "student1")
    admin = login(stack, "admin")
    repair = login(stack, "repair1")
    repair_id = user_id(stack, admin, "repair1")
    start, end = future_slot(days=6, hour=10)

    booking = httpx.post(
        f"{stack.m1_url}/api/v1/bookings",
        headers=auth(student),
        json={"seat_id": 1, "start_at": start, "end_at": end},
        timeout=10,
    )
    assert booking.status_code == 201, booking.text
    booking_id = booking.json()["id"]

    state_before = seat_state(stack, 1, 1)
    assert {item["source"] for item in state_before["restrictions"]} == {"M1_BOOKING"}

    order = create_order(stack, student, 1, "集成测试：来源追溯")
    assert order_action(
        stack, admin, order["id"], "assign", {"assignee_id": repair_id}
    ).status_code == 200
    blocked = order_action(stack, repair, order["id"], "start")
    assert blocked.status_code == 409
    assert blocked.json()["code"] == "SPACE_HAS_BOOKINGS"

    cancelled = httpx.post(
        f"{stack.m1_url}/api/v1/bookings/{booking_id}/cancel",
        headers=auth(student),
        timeout=10,
    )
    assert cancelled.status_code == 200
    assert order_action(stack, repair, order["id"], "start").status_code == 200

    state_after = seat_state(stack, 1, 1)
    assert {item["source"] for item in state_after["restrictions"]} == {"M3_REPAIR"}


def test_restriction_writeback_is_idempotent(stack: Stack):
    start, end = future_slot(days=7, hour=10)
    payload = {
        "source": "M2_ROOM",
        "source_ref": "it-idempotent-1",
        "scope_type": "space",
        "scope_id": 1,
        "start_at": start,
        "end_at": end,
    }
    headers = {"X-Service-Token": "dev-m2-token", "Idempotency-Key": "it-1"}

    first = httpx.post(
        f"{stack.m1_url}/internal/v1/restrictions",
        headers=headers,
        json=payload,
        timeout=10,
    )
    second = httpx.post(
        f"{stack.m1_url}/internal/v1/restrictions",
        headers=headers,
        json=payload,
        timeout=10,
    )

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["id"] == second.json()["id"]
    assert len(availability(stack, 1, start, end)["active_restrictions"]) == 1

    released = httpx.delete(
        f"{stack.m1_url}/internal/v1/restrictions/M2_ROOM/it-idempotent-1",
        headers={"X-Service-Token": "dev-m2-token"},
        timeout=10,
    )
    assert released.status_code == 204
    assert availability(stack, 1, start, end)["available"] is True


def test_history_rebook_and_seat_stats(stack: Stack):
    student = login(stack, "student1")
    room_admin = login(stack, "roomadmin1")
    start, end = future_slot(days=9, hour=10)

    created = httpx.post(
        f"{stack.m1_url}/api/v1/bookings",
        headers=auth(student),
        json={"seat_id": 1, "start_at": start, "end_at": end},
        timeout=10,
    )
    assert created.status_code == 201, created.text

    history = httpx.get(
        f"{stack.m1_url}/api/v1/bookings/me",
        headers=auth(student),
        timeout=10,
    )
    assert history.status_code == 200
    assert history.json()["total"] == 1

    next_start, next_end = future_slot(days=10, hour=10)
    rebooked = httpx.post(
        f"{stack.m1_url}/api/v1/bookings",
        headers=auth(student),
        json={"seat_id": 1, "start_at": next_start, "end_at": next_end},
        timeout=10,
    )
    assert rebooked.status_code == 201, rebooked.text

    stats = httpx.get(
        f"{stack.m1_url}/api/v1/admin/seat-stats",
        headers=auth(room_admin),
        params={"from": start, "to": end},
        timeout=10,
    )
    assert stats.status_code == 200, stats.text
    seats = {item["seat_id"]: item for item in stats.json()["seats"]}
    assert seats[1]["bookings"] == 1


def test_cross_service_permissions(stack: Stack):
    student = login(stack, "student1")
    operations = login(stack, "ops1")
    admin = login(stack, "admin")
    repair_id = user_id(stack, admin, "repair1")
    start, end = future_slot(days=8, hour=10)

    application = create_application(stack, student, 1, start, end)
    approve = decide_application(stack, student, application["id"], "approve")
    assert approve.status_code == 403

    order = create_order(stack, student, 1, "集成测试：权限")
    assign = order_action(
        stack, operations, order["id"], "assign", {"assignee_id": repair_id}
    )
    assert assign.status_code == 403
