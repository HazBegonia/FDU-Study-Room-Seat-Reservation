from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.catalog.models import Seat, Space, SpaceOpenException, SpaceOpenRule
from app.catalog.schemas import (
    CreateSeatRequest,
    CreateSpaceRequest,
    OpenExceptionIn,
    OpenRuleIn,
    OpenRulesOut,
    OpenRulesRequest,
    UpdateSeatRequest,
    UpdateSpaceRequest,
)
from app.shared.errors import ApiError

SOCKET_TYPES = {"fixed", "rail"}
CATEGORIES = {"public", "department"}
DEFAULT_OPEN_RULES: tuple[tuple[int, str, str], ...] = tuple(
    [(weekday, "08:00", "22:00") for weekday in range(1, 6)]
    + [(weekday, "09:00", "21:00") for weekday in (6, 7)]
)


def list_spaces(
    db: Session,
    department_id: int | None,
    category: str | None,
    page: int,
    page_size: int,
) -> tuple[list[Space], int]:
    stmt = select(Space)
    if department_id is not None:
        stmt = stmt.where(Space.department_id == department_id)
    if category is not None:
        stmt = stmt.where(Space.category == category)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = db.scalars(
        stmt.order_by(Space.id).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return list(items), total


def get_space(db: Session, space_id: int) -> Space:
    space = db.get(Space, space_id)
    if space is None:
        raise ApiError(404, "SPACE_NOT_FOUND", "空间不存在")
    return space


def add_default_open_rules(db: Session, space_id: int) -> None:
    for weekday, open_time, close_time in DEFAULT_OPEN_RULES:
        db.add(
            SpaceOpenRule(
                space_id=space_id,
                weekday=weekday,
                open_time=open_time,
                close_time=close_time,
            )
        )


def create_space(db: Session, payload: CreateSpaceRequest) -> Space:
    if payload.category not in CATEGORIES:
        raise ApiError(422, "INVALID_CATEGORY", "空间类型只能是 public 或 department")
    if payload.category == "department" and payload.department_id is None:
        raise ApiError(422, "DEPARTMENT_REQUIRED", "院系自习室必须指定院系")
    if db.scalar(select(Space.id).where(Space.code == payload.code)) is not None:
        raise ApiError(409, "SPACE_CODE_EXISTS", "空间编号已存在")
    space = Space(
        code=payload.code,
        name=payload.name,
        department_id=payload.department_id,
        category=payload.category,
    )
    db.add(space)
    db.flush()
    add_default_open_rules(db, space.id)
    db.commit()
    db.refresh(space)
    return space


def update_space(db: Session, space_id: int, payload: UpdateSpaceRequest) -> Space:
    space = db.scalar(select(Space).where(Space.id == space_id).with_for_update())
    if space is None:
        raise ApiError(404, "SPACE_NOT_FOUND", "空间不存在")
    if space.version != payload.version:
        raise ApiError(409, "VERSION_CONFLICT", "空间已被其他请求修改，请刷新后重试")
    if payload.category is not None and payload.category not in CATEGORIES:
        raise ApiError(422, "INVALID_CATEGORY", "空间类型只能是 public 或 department")
    if payload.status is not None and payload.status not in {"ENABLED", "DISABLED"}:
        raise ApiError(422, "INVALID_STATUS", "状态只能是 ENABLED 或 DISABLED")
    if payload.name is not None:
        space.name = payload.name
    if payload.department_id is not None:
        space.department_id = payload.department_id
    if payload.category is not None:
        space.category = payload.category
    if payload.status is not None:
        space.status = payload.status
    space.version += 1
    db.commit()
    db.refresh(space)
    return space


def get_seat(db: Session, seat_id: int) -> Seat:
    seat = db.get(Seat, seat_id)
    if seat is None:
        raise ApiError(404, "SEAT_NOT_FOUND", "座位不存在")
    return seat


def list_seats(
    db: Session,
    space_id: int,
    socket_type: str | None,
    page: int,
    page_size: int,
) -> tuple[list[Seat], int]:
    get_space(db, space_id)
    seats = list(
        db.scalars(select(Seat).where(Seat.space_id == space_id).order_by(Seat.id)).all()
    )
    if socket_type is not None:
        if socket_type == "ordinary":
            seats = [seat for seat in seats if not (seat.socket_types or [])]
        elif socket_type in SOCKET_TYPES:
            seats = [seat for seat in seats if socket_type in (seat.socket_types or [])]
        else:
            raise ApiError(
                422,
                "INVALID_SOCKET_TYPE",
                "插座类型只能是 fixed、rail 或 ordinary",
            )
    total = len(seats)
    start = (page - 1) * page_size
    return seats[start : start + page_size], total


def create_seat(db: Session, space_id: int, payload: CreateSeatRequest) -> Seat:
    get_space(db, space_id)
    _validate_socket_types(payload.socket_types)
    if (
        db.scalar(
            select(Seat.id).where(Seat.space_id == space_id, Seat.code == payload.code)
        )
        is not None
    ):
        raise ApiError(409, "SEAT_CODE_EXISTS", "同一空间内座位编号不能重复")
    seat = Seat(
        space_id=space_id,
        code=payload.code,
        socket_types=payload.socket_types,
    )
    db.add(seat)
    db.commit()
    db.refresh(seat)
    return seat


def update_seat(db: Session, seat_id: int, payload: UpdateSeatRequest) -> Seat:
    seat = db.scalar(select(Seat).where(Seat.id == seat_id).with_for_update())
    if seat is None:
        raise ApiError(404, "SEAT_NOT_FOUND", "座位不存在")
    if seat.version != payload.version:
        raise ApiError(409, "VERSION_CONFLICT", "座位已被其他请求修改，请刷新后重试")
    if payload.socket_types is not None:
        _validate_socket_types(payload.socket_types)
        seat.socket_types = payload.socket_types
    if payload.code is not None:
        duplicate = db.scalar(
            select(Seat.id).where(
                Seat.space_id == seat.space_id,
                Seat.code == payload.code,
                Seat.id != seat.id,
            )
        )
        if duplicate is not None:
            raise ApiError(409, "SEAT_CODE_EXISTS", "同一空间内座位编号不能重复")
        seat.code = payload.code
    if payload.status is not None:
        if payload.status not in {"ENABLED", "DISABLED"}:
            raise ApiError(422, "INVALID_STATUS", "状态只能是 ENABLED 或 DISABLED")
        seat.status = payload.status
    seat.version += 1
    db.commit()
    db.refresh(seat)
    return seat


def get_open_rules(db: Session, space_id: int) -> OpenRulesOut:
    get_space(db, space_id)
    rules = db.scalars(
        select(SpaceOpenRule).where(SpaceOpenRule.space_id == space_id).order_by(SpaceOpenRule.id)
    ).all()
    exceptions = db.scalars(
        select(SpaceOpenException)
        .where(SpaceOpenException.space_id == space_id)
        .order_by(SpaceOpenException.date)
    ).all()
    return OpenRulesOut(
        space_id=space_id,
        rules=[OpenRuleIn.model_validate(rule) for rule in rules],
        exceptions=[OpenExceptionIn.model_validate(item) for item in exceptions],
    )


def replace_open_rules(db: Session, space_id: int, payload: OpenRulesRequest) -> OpenRulesOut:
    get_space(db, space_id)
    for rule in payload.rules:
        if rule.open_time >= rule.close_time:
            raise ApiError(422, "INVALID_OPEN_RULE", "开放结束时间必须晚于开始时间")
    db.execute(delete(SpaceOpenRule).where(SpaceOpenRule.space_id == space_id))
    db.execute(delete(SpaceOpenException).where(SpaceOpenException.space_id == space_id))
    for rule in payload.rules:
        db.add(
            SpaceOpenRule(
                space_id=space_id,
                weekday=rule.weekday,
                open_time=rule.open_time,
                close_time=rule.close_time,
                valid_from=rule.valid_from,
                valid_to=rule.valid_to,
            )
        )
    for item in payload.exceptions:
        db.add(
            SpaceOpenException(
                space_id=space_id,
                date=item.date,
                is_closed=item.is_closed,
                open_time=item.open_time,
                close_time=item.close_time,
            )
        )
    db.commit()
    return get_open_rules(db, space_id)


def _validate_socket_types(socket_types: list[str]) -> None:
    unknown = set(socket_types) - SOCKET_TYPES
    if unknown:
        raise ApiError(
            422,
            "INVALID_SOCKET_TYPE",
            "插座类型只能是 fixed 或 rail",
            {"invalid": sorted(unknown)},
        )
