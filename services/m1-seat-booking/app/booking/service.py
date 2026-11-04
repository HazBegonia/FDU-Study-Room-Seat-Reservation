import secrets
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

from sqlalchemy import Select, and_, false, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.booking.audit import emit
from app.booking.models import Booking, CheckinCode, SeatMutex, SeatRestriction, Violation, utcnow
from app.booking.schemas import CreateBookingRequest, RestrictionRequest
from app.d_client import DClient
from app.shared.config import get_settings
from app.shared.deps import UserContext
from app.shared.errors import ApiError
from app.shared.time import (
    is_open,
    is_whole_hour,
    now_utc,
    open_minutes_between,
    to_business,
    to_utc_naive,
)

if TYPE_CHECKING:
    from app.audit_client import AuditClient
    from app.notification_client import NotificationClient


def validate_interval(start_at: datetime, end_at: datetime) -> tuple[datetime, datetime]:
    start = to_utc_naive(start_at)
    end = to_utc_naive(end_at)
    if not is_whole_hour(start) or not is_whole_hour(end):
        raise ApiError(422, "INVALID_TIME_RANGE", "预约时间必须以整点为单位")
    if end <= start:
        raise ApiError(422, "INVALID_TIME_RANGE", "结束时间必须晚于开始时间")
    limit = timedelta(hours=get_settings().max_booking_hours)
    if end - start > limit:
        raise ApiError(422, "DURATION_EXCEEDED", "单次预约超过最大时长")
    if start < now_utc() - timedelta(minutes=1):
        raise ApiError(422, "INVALID_TIME_RANGE", "不能预约过去的时间")
    return start, end


def list_spaces(
    user: UserContext,
    client: DClient,
    department_id: int | None,
    category: str | None,
) -> dict[str, Any]:
    data = client.list_spaces(user.token, department_id, category)
    items = data.get("items", [])
    if "m1.booking.read_all" not in user.permissions:
        items = [
            item
            for item in items
            if not (
                item.get("category") == "department"
                and item.get("department_id") != user.department_id
            )
        ]
    return {
        "items": items,
        "page": data.get("page", 1),
        "page_size": data.get("page_size", len(items) or 1),
        "total": len(items),
    }


def list_bookable_seats(
    db: Session,
    user: UserContext,
    client: DClient,
    space_id: int,
    start_at: datetime,
    end_at: datetime,
    socket_type: str | None,
) -> list[dict[str, Any]]:
    start, end = validate_interval(start_at, end_at)
    space = client.get_space(user.token, space_id)
    _check_department(user, space)
    if space.get("status") != "ENABLED":
        return []
    rules = client.get_open_rules(user.token, space_id)
    if not is_open(rules, start, end):
        return []
    data = client.list_seats(user.token, space_id, socket_type)
    seats = data.get("items", [])
    seat_ids = [int(seat["id"]) for seat in seats]
    restrictions = list(
        db.scalars(_restrictions_query(seat_ids, space_id, start, end)).all()
    )
    blocked_seats = {
        restriction.scope_id
        for restriction in restrictions
        if restriction.scope_type == "seat"
    }
    space_blocked = any(restriction.scope_type == "space" for restriction in restrictions)
    result = []
    for seat in seats:
        if seat.get("status") != "ENABLED":
            continue
        if space_blocked or int(seat["id"]) in blocked_seats:
            continue
        result.append({**seat, "bookable": True})
    return result


def create_booking(
    db: Session,
    user: UserContext,
    client: DClient,
    payload: CreateBookingRequest,
) -> Booking:
    start, end = validate_interval(payload.start_at, payload.end_at)
    seat = client.get_seat(user.token, payload.seat_id)
    space = client.get_space(user.token, int(seat["space_id"]))
    if seat.get("status") != "ENABLED":
        raise ApiError(409, "SEAT_DISABLED", "座位已停用")
    if space.get("status") != "ENABLED":
        raise ApiError(409, "SPACE_CLOSED", "自习室已停用")
    _check_department(user, space)
    rules = client.get_open_rules(user.token, int(space["id"]))
    if not is_open(rules, start, end):
        raise ApiError(422, "SPACE_CLOSED", "预约时段不在开放时间内")

    _lock_seat(db, payload.seat_id)
    conflict = db.scalar(
        select(SeatRestriction.id).where(
            SeatRestriction.status == "ACTIVE",
            or_(
                and_(
                    SeatRestriction.scope_type == "seat",
                    SeatRestriction.scope_id == payload.seat_id,
                ),
                and_(
                    SeatRestriction.scope_type == "space",
                    SeatRestriction.scope_id == int(space["id"]),
                ),
            ),
            _overlap(start, end),
        )
    )
    if conflict is not None:
        raise ApiError(409, "BOOKING_CONFLICT", "该时段已被占用")

    booking = Booking(
        user_id=user.user_id,
        seat_id=payload.seat_id,
        space_id=int(space["id"]),
        start_at=start,
        end_at=end,
        status="PENDING_CHECKIN",
    )
    db.add(booking)
    db.flush()
    db.add(
        SeatRestriction(
            source="M1_BOOKING",
            source_ref=str(booking.id),
            scope_type="seat",
            scope_id=payload.seat_id,
            start_at=start,
            end_at=end,
            status="ACTIVE",
        )
    )
    db.commit()
    db.refresh(booking)
    return booking


def get_booking(db: Session, user: UserContext, booking_id: int) -> Booking:
    booking = db.get(Booking, booking_id)
    if booking is None:
        raise ApiError(404, "BOOKING_NOT_FOUND", "预约不存在")
    if (
        booking.user_id != user.user_id
        and "m1.booking.read_all" not in user.permissions
    ):
        raise ApiError(403, "FORBIDDEN", "无权查看该预约")
    return booking


def list_my_bookings(
    db: Session,
    user: UserContext,
    status: str | None,
    page: int,
    page_size: int,
) -> tuple[list[Booking], int]:
    stmt = select(Booking).where(Booking.user_id == user.user_id)
    if status is not None:
        stmt = stmt.where(Booking.status == status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = db.scalars(
        stmt.order_by(Booking.start_at.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return list(items), total


def cancel_booking(db: Session, user: UserContext, booking_id: int) -> Booking:
    booking = get_booking(db, user, booking_id)
    if booking.user_id != user.user_id:
        raise ApiError(403, "FORBIDDEN", "只能取消本人的预约")
    if booking.status not in {"PENDING_CHECKIN", "CHECKED_IN"}:
        raise ApiError(409, "INVALID_STATE", "当前状态不能取消")
    booking.status = "CANCELLED"
    booking.cancelled_at = now_utc()
    _release_restriction(db, "M1_BOOKING", str(booking.id))
    db.commit()
    db.refresh(booking)
    return booking


def check_in(db: Session, user: UserContext, booking_id: int, code: str) -> Booking:
    booking = get_booking(db, user, booking_id)
    if booking.user_id != user.user_id:
        raise ApiError(403, "FORBIDDEN", "只能为本人预约签到")
    if booking.status != "PENDING_CHECKIN":
        raise ApiError(409, "INVALID_STATE", "当前状态不能签到")
    now = now_utc()
    window = timedelta(minutes=get_settings().checkin_window_minutes)
    if now < booking.start_at:
        raise ApiError(409, "CHECKIN_NOT_STARTED", "预约尚未开始")
    if now > booking.start_at + window:
        raise ApiError(409, "CHECKIN_EXPIRED", "已超过签到时间")
    expected = get_checkin_code(db, booking.space_id)
    if not secrets.compare_digest(expected.code, code):
        raise ApiError(422, "INVALID_CHECKIN_CODE", "签到码不正确")
    booking.status = "CHECKED_IN"
    booking.checked_in_at = now
    db.commit()
    db.refresh(booking)
    return booking


def get_checkin_code(db: Session, space_id: int) -> CheckinCode:
    valid_date = to_business(now_utc()).date()
    code = db.scalar(
        select(CheckinCode).where(
            CheckinCode.space_id == space_id,
            CheckinCode.valid_date == valid_date,
        )
    )
    if code is not None:
        return code
    code = CheckinCode(
        space_id=space_id,
        code=f"{secrets.randbelow(1_000_000):06d}",
        valid_date=valid_date,
    )
    try:
        db.add(code)
        db.commit()
        db.refresh(code)
    except IntegrityError:
        db.rollback()
        code = db.scalar(
            select(CheckinCode).where(
                CheckinCode.space_id == space_id,
                CheckinCode.valid_date == valid_date,
            )
        )
        if code is None:
            raise
    return code


def _overlap_minutes(
    start: datetime,
    end: datetime,
    range_start: datetime,
    range_end: datetime,
) -> float:
    overlap_start = max(start, range_start)
    overlap_end = min(end, range_end)
    if overlap_end <= overlap_start:
        return 0.0
    return (overlap_end - overlap_start).total_seconds() / 60


def _utilization(booked_minutes: float, seat_count: int, open_minutes: int) -> float:
    capacity = seat_count * open_minutes
    if capacity <= 0:
        return 0.0
    return round(min(booked_minutes / capacity, 1.0), 4)


def _open_minutes_by_space(
    user: UserContext,
    client: DClient,
    space_ids: set[int],
    start: datetime,
    end: datetime,
) -> dict[int, int]:
    return {
        space_id: open_minutes_between(client.get_open_rules(user.token, space_id), start, end)
        for space_id in space_ids
    }


def _seat_counts_by_space(
    user: UserContext,
    client: DClient,
    space_ids: set[int],
) -> dict[int, int]:
    counts: dict[int, int] = {}
    for space_id in space_ids:
        seats = client.list_seats(user.token, space_id).get("items", [])
        counts[space_id] = sum(1 for seat in seats if seat.get("status") == "ENABLED")
    return counts


def space_stats(
    db: Session,
    user: UserContext,
    client: DClient,
    start_at: datetime,
    end_at: datetime,
) -> list[dict[str, Any]]:
    start = to_utc_naive(start_at)
    end = to_utc_naive(end_at)
    booking_rows = db.execute(
        select(Booking.space_id, func.count(Booking.id))
        .where(
            Booking.end_at > start,
            Booking.start_at < end,
            Booking.status != "CANCELLED",
        )
        .group_by(Booking.space_id)
    ).all()
    violation_rows = db.execute(
        select(Booking.space_id, func.count(Violation.id))
        .join(Booking, Violation.booking_id == Booking.id)
        .where(Booking.end_at > start, Booking.start_at < end)
        .group_by(Booking.space_id)
    ).all()
    booked_rows = db.execute(
        select(Booking.space_id, Booking.start_at, Booking.end_at).where(
            Booking.end_at > start,
            Booking.start_at < end,
            Booking.status != "CANCELLED",
        )
    ).all()
    bookings = {space_id: count for space_id, count in booking_rows}
    violations = {space_id: count for space_id, count in violation_rows}
    booked_minutes: dict[int, float] = {}
    for space_id, booking_start, booking_end in booked_rows:
        booked_minutes[space_id] = booked_minutes.get(space_id, 0.0) + _overlap_minutes(
            booking_start, booking_end, start, end
        )
    space_ids = set(bookings) | set(violations) | set(booked_minutes)
    seat_counts = _seat_counts_by_space(user, client, space_ids)
    open_minutes = _open_minutes_by_space(user, client, space_ids, start, end)
    return [
        {
            "space_id": space_id,
            "bookings": bookings.get(space_id, 0),
            "violations": violations.get(space_id, 0),
            "utilization": _utilization(
                booked_minutes.get(space_id, 0.0),
                seat_counts.get(space_id, 0),
                open_minutes.get(space_id, 0),
            ),
        }
        for space_id in sorted(space_ids)
    ]


def seat_stats(
    db: Session,
    user: UserContext,
    client: DClient,
    start_at: datetime,
    end_at: datetime,
) -> list[dict[str, Any]]:
    start = to_utc_naive(start_at)
    end = to_utc_naive(end_at)
    booking_rows = db.execute(
        select(Booking.seat_id, Booking.space_id, func.count(Booking.id))
        .where(
            Booking.end_at > start,
            Booking.start_at < end,
            Booking.status != "CANCELLED",
        )
        .group_by(Booking.seat_id, Booking.space_id)
    ).all()
    violation_rows = db.execute(
        select(Booking.seat_id, Booking.space_id, func.count(Violation.id))
        .join(Booking, Violation.booking_id == Booking.id)
        .where(Booking.end_at > start, Booking.start_at < end)
        .group_by(Booking.seat_id, Booking.space_id)
    ).all()
    booked_rows = db.execute(
        select(
            Booking.seat_id,
            Booking.space_id,
            Booking.start_at,
            Booking.end_at,
        ).where(
            Booking.end_at > start,
            Booking.start_at < end,
            Booking.status != "CANCELLED",
        )
    ).all()
    bookings = {
        (seat_id, space_id): count for seat_id, space_id, count in booking_rows
    }
    violations = {
        (seat_id, space_id): count for seat_id, space_id, count in violation_rows
    }
    booked_minutes: dict[tuple[int, int], float] = {}
    for seat_id, space_id, booking_start, booking_end in booked_rows:
        key = (seat_id, space_id)
        booked_minutes[key] = booked_minutes.get(key, 0.0) + _overlap_minutes(
            booking_start, booking_end, start, end
        )
    keys = set(bookings) | set(violations) | set(booked_minutes)
    space_ids = {space_id for _, space_id in keys}
    open_minutes = _open_minutes_by_space(user, client, space_ids, start, end)
    return [
        {
            "seat_id": seat_id,
            "space_id": space_id,
            "bookings": bookings.get((seat_id, space_id), 0),
            "violations": violations.get((seat_id, space_id), 0),
            "utilization": _utilization(
                booked_minutes.get((seat_id, space_id), 0.0),
                1,
                open_minutes.get(space_id, 0),
            ),
        }
        for seat_id, space_id in sorted(keys)
    ]


def active_bookings(db: Session, space_id: int) -> list[Booking]:
    now = now_utc()
    return list(
        db.scalars(
            select(Booking)
            .where(
                Booking.space_id == space_id,
                Booking.status.in_(["PENDING_CHECKIN", "CHECKED_IN"]),
                Booking.end_at > now,
            )
            .order_by(Booking.start_at)
        ).all()
    )


def process_no_shows(
    db: Session,
    client: "NotificationClient | None" = None,
    at: datetime | None = None,
    audit: "AuditClient | None" = None,
) -> int:
    now = at or now_utc()
    cutoff = now - timedelta(minutes=get_settings().checkin_window_minutes)
    bookings = db.scalars(
        select(Booking).where(
            Booking.status == "PENDING_CHECKIN",
            Booking.start_at <= cutoff,
        )
    ).all()
    for booking in bookings:
        if client is not None:
            _notify(
                client,
                booking,
                suffix="no-show",
                notification_type="BOOKING_NO_SHOW",
                title="预约已自动取消",
                body="超过签到时间未签到，预约已取消并记录违约",
            )
        booking.status = "NO_SHOW"
        _release_restriction(db, "M1_BOOKING", str(booking.id))
        db.add(
            Violation(
                user_id=booking.user_id,
                booking_id=booking.id,
                reason="NO_SHOW",
            )
        )
        if audit is not None:
            emit(
                audit,
                actor_type="SYSTEM",
                actor_id="m1-job",
                action="m1.booking.no_show",
                object_type="booking",
                object_id=str(booking.id),
                change_summary={"reason": "NO_SHOW"},
            )
    db.commit()
    return len(bookings)


def _notify(
    client: "NotificationClient",
    booking: Booking,
    suffix: str,
    notification_type: str,
    title: str,
    body: str,
) -> bool:
    try:
        client.send(
            {
                "event_id": f"booking-{booking.id}-{suffix}",
                "source": "m1",
                "recipient_id": booking.user_id,
                "type": notification_type,
                "object_type": "booking",
                "object_id": str(booking.id),
                "content": {"title": title, "body": body},
                "expires_at": booking.end_at.isoformat(),
            }
        )
    except ApiError:
        return False
    return True


def create_restriction(db: Session, payload: RestrictionRequest) -> SeatRestriction:
    if payload.source == "M2_ROOM" and (payload.start_at is None or payload.end_at is None):
        raise ApiError(422, "INVALID_TIME_RANGE", "整教室占用必须包含起止时间")
    start = to_utc_naive(payload.start_at) if payload.start_at else None
    end = to_utc_naive(payload.end_at) if payload.end_at else None
    if start and end and end <= start:
        raise ApiError(422, "INVALID_TIME_RANGE", "结束时间必须晚于开始时间")
    existing = db.scalar(
        select(SeatRestriction).where(
            SeatRestriction.source == payload.source,
            SeatRestriction.source_ref == payload.source_ref,
            SeatRestriction.scope_type == payload.scope_type,
            SeatRestriction.scope_id == payload.scope_id,
        )
    )
    if existing is not None:
        return existing
    restriction = SeatRestriction(
        source=payload.source,
        source_ref=payload.source_ref,
        scope_type=payload.scope_type,
        scope_id=payload.scope_id,
        start_at=start,
        end_at=end,
        status="ACTIVE",
    )
    db.add(restriction)
    try:
        db.commit()
        db.refresh(restriction)
    except IntegrityError:
        db.rollback()
        existing = db.scalar(
            select(SeatRestriction).where(
                SeatRestriction.source == payload.source,
                SeatRestriction.source_ref == payload.source_ref,
                SeatRestriction.scope_type == payload.scope_type,
                SeatRestriction.scope_id == payload.scope_id,
            )
        )
        if existing is None:
            raise
        return existing
    return restriction


def release_restriction(db: Session, source: str, source_ref: str) -> bool:
    released = _release_restriction(db, source, source_ref)
    db.commit()
    return released


def seat_state(
    db: Session,
    seat_id: int,
    space_id: int | None,
) -> dict[str, Any]:
    stmt = select(SeatRestriction).where(
        SeatRestriction.status == "ACTIVE",
        or_(
            and_(
                SeatRestriction.scope_type == "seat",
                SeatRestriction.scope_id == seat_id,
            ),
            and_(
                SeatRestriction.scope_type == "space",
                SeatRestriction.scope_id == space_id,
            )
            if space_id is not None
            else false(),
        ),
    )
    restrictions = list(db.scalars(stmt).all())
    return {
        "seat_id": seat_id,
        "bookable": not restrictions,
        "restrictions": restrictions,
    }


def space_availability(
    db: Session,
    space_id: int,
    start_at: datetime,
    end_at: datetime,
) -> dict[str, Any]:
    start, end = to_utc_naive(start_at), to_utc_naive(end_at)
    restrictions = list(
        db.scalars(_restrictions_query([], space_id, start, end)).all()
    )
    bookings = list(
        db.scalars(
            select(Booking).where(
                Booking.space_id == space_id,
                Booking.status.in_(["PENDING_CHECKIN", "CHECKED_IN"]),
                Booking.start_at < end,
                Booking.end_at > start,
            )
        ).all()
    )
    return {
        "space_id": space_id,
        "start_at": start,
        "end_at": end,
        "available": not restrictions and not bookings,
        "active_restrictions": restrictions,
        "active_bookings": bookings,
    }


def _restrictions_query(
    seat_ids: list[int],
    space_id: int,
    start: datetime,
    end: datetime,
) -> Select[SeatRestriction]:
    seat_condition = and_(
        SeatRestriction.scope_type == "seat",
        SeatRestriction.scope_id.in_(seat_ids),
    ) if seat_ids else false()
    return select(SeatRestriction).where(
        SeatRestriction.status == "ACTIVE",
        or_(
            seat_condition,
            and_(
                SeatRestriction.scope_type == "space",
                SeatRestriction.scope_id == space_id,
            ),
        ),
        _overlap(start, end),
    )


def _overlap(start: datetime, end: datetime):
    return and_(
        or_(SeatRestriction.start_at.is_(None), SeatRestriction.start_at < end),
        or_(SeatRestriction.end_at.is_(None), SeatRestriction.end_at > start),
    )


def _release_restriction(db: Session, source: str, source_ref: str) -> bool:
    restriction = db.scalar(
        select(SeatRestriction).where(
            SeatRestriction.source == source,
            SeatRestriction.source_ref == source_ref,
        )
    )
    if restriction is None or restriction.status != "ACTIVE":
        return False
    restriction.status = "RELEASED"
    restriction.released_at = utcnow()
    return True


def _lock_seat(db: Session, seat_id: int) -> None:
    try:
        with db.begin_nested():
            db.add(SeatMutex(seat_id=seat_id))
            db.flush()
    except IntegrityError:
        pass
    db.scalar(select(SeatMutex).where(SeatMutex.seat_id == seat_id).with_for_update())


def _check_department(user: UserContext, space: dict[str, Any]) -> None:
    if space.get("category") == "department" and space.get("department_id") != user.department_id:
        raise ApiError(403, "FORBIDDEN", "只能预约本院系的自习室")
