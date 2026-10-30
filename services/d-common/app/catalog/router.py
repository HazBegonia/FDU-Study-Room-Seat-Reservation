from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.audit.service import record_event
from app.catalog.schemas import (
    CreateSeatRequest,
    CreateSpaceRequest,
    OpenRulesOut,
    OpenRulesRequest,
    SeatOut,
    SeatPage,
    SpaceOut,
    SpacePage,
    UpdateSeatRequest,
    UpdateSpaceRequest,
)
from app.catalog.service import (
    create_seat,
    create_space,
    get_open_rules,
    get_seat,
    get_space,
    list_seats,
    list_spaces,
    replace_open_rules,
    update_seat,
    update_space,
)
from app.identity.models import User
from app.shared.db import get_db
from app.shared.deps import get_current_user, require_permission

router = APIRouter()
_catalog_manager = require_permission("d.catalog.manage")


@router.get("/api/v1/spaces", response_model=SpacePage, tags=["spaces"])
def list_spaces_endpoint(
    department_id: int | None = None,
    category: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> SpacePage:
    items, total = list_spaces(db, department_id, category, page, page_size)
    return SpacePage(
        items=[SpaceOut.model_validate(item) for item in items],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.post("/api/v1/spaces", response_model=SpaceOut, status_code=201, tags=["spaces"])
def create_space_endpoint(
    payload: CreateSpaceRequest,
    request: Request,
    db: Session = Depends(get_db),
    _user: User = Depends(_catalog_manager),
) -> SpaceOut:
    space = create_space(db, payload)
    record_event(
        db,
        source="d",
        actor_type="USER",
        actor_id=str(_user.id),
        action="d.catalog.space.create",
        object_type="space",
        object_id=str(space.id),
        change_summary={"code": space.code, "name": space.name},
        request_id=request.state.request_id,
    )
    db.commit()
    return SpaceOut.model_validate(space)


@router.get("/api/v1/spaces/{space_id}", response_model=SpaceOut, tags=["spaces"])
def get_space_endpoint(
    space_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> SpaceOut:
    return SpaceOut.model_validate(get_space(db, space_id))


@router.patch("/api/v1/spaces/{space_id}", response_model=SpaceOut, tags=["spaces"])
def update_space_endpoint(
    space_id: int,
    payload: UpdateSpaceRequest,
    request: Request,
    db: Session = Depends(get_db),
    _user: User = Depends(_catalog_manager),
) -> SpaceOut:
    space = update_space(db, space_id, payload)
    record_event(
        db,
        source="d",
        actor_type="USER",
        actor_id=str(_user.id),
        action="d.catalog.space.update",
        object_type="space",
        object_id=str(space_id),
        change_summary=payload.model_dump(exclude_none=True),
        request_id=request.state.request_id,
    )
    db.commit()
    return SpaceOut.model_validate(space)


@router.get("/api/v1/spaces/{space_id}/seats", response_model=SeatPage, tags=["seats"])
def list_seats_endpoint(
    space_id: int,
    socket_type: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> SeatPage:
    items, total = list_seats(db, space_id, socket_type, page, page_size)
    return SeatPage(
        items=[SeatOut.model_validate(item) for item in items],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.post(
    "/api/v1/spaces/{space_id}/seats",
    response_model=SeatOut,
    status_code=201,
    tags=["seats"],
)
def create_seat_endpoint(
    space_id: int,
    payload: CreateSeatRequest,
    request: Request,
    db: Session = Depends(get_db),
    _user: User = Depends(_catalog_manager),
) -> SeatOut:
    seat = create_seat(db, space_id, payload)
    record_event(
        db,
        source="d",
        actor_type="USER",
        actor_id=str(_user.id),
        action="d.catalog.seat.create",
        object_type="seat",
        object_id=str(seat.id),
        change_summary={"space_id": space_id, "code": seat.code},
        request_id=request.state.request_id,
    )
    db.commit()
    return SeatOut.model_validate(seat)


@router.get("/api/v1/seats/{seat_id}", response_model=SeatOut, tags=["seats"])
def get_seat_endpoint(
    seat_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> SeatOut:
    return SeatOut.model_validate(get_seat(db, seat_id))


@router.patch("/api/v1/seats/{seat_id}", response_model=SeatOut, tags=["seats"])
def update_seat_endpoint(
    seat_id: int,
    payload: UpdateSeatRequest,
    request: Request,
    db: Session = Depends(get_db),
    _user: User = Depends(_catalog_manager),
) -> SeatOut:
    seat = update_seat(db, seat_id, payload)
    record_event(
        db,
        source="d",
        actor_type="USER",
        actor_id=str(_user.id),
        action="d.catalog.seat.update",
        object_type="seat",
        object_id=str(seat_id),
        change_summary=payload.model_dump(exclude_none=True),
        request_id=request.state.request_id,
    )
    db.commit()
    return SeatOut.model_validate(seat)


@router.get(
    "/api/v1/spaces/{space_id}/open-rules",
    response_model=OpenRulesOut,
    tags=["open-rules"],
)
def get_open_rules_endpoint(
    space_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> OpenRulesOut:
    return get_open_rules(db, space_id)


@router.put(
    "/api/v1/spaces/{space_id}/open-rules",
    response_model=OpenRulesOut,
    tags=["open-rules"],
)
def replace_open_rules_endpoint(
    space_id: int,
    payload: OpenRulesRequest,
    request: Request,
    db: Session = Depends(get_db),
    _user: User = Depends(_catalog_manager),
) -> OpenRulesOut:
    result = replace_open_rules(db, space_id, payload)
    record_event(
        db,
        source="d",
        actor_type="USER",
        actor_id=str(_user.id),
        action="d.catalog.open_rules.set",
        object_type="space",
        object_id=str(space_id),
        change_summary={"rules": len(payload.rules), "exceptions": len(payload.exceptions)},
        request_id=request.state.request_id,
    )
    db.commit()
    return result
