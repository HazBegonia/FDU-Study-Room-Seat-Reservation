from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from sqlalchemy.orm import Session

from app.audit_client import AuditClient, get_audit_client
from app.booking.audit import emit_for_user
from app.booking.schemas import (
    AvailabilityOut,
    BookingOut,
    BookingPage,
    CheckinCodeOut,
    CheckinRequest,
    CreateBookingRequest,
    RestrictionOut,
    RestrictionRequest,
    SeatOut,
    SeatPage,
    SeatStateOut,
    SeatStats,
    SeatStatsOut,
    SpacePage,
    SpaceStats,
    StatsOut,
)
from app.booking.service import (
    active_bookings,
    cancel_booking,
    check_in,
    create_booking,
    create_restriction,
    get_booking,
    get_checkin_code,
    list_bookable_seats,
    list_my_bookings,
    list_spaces,
    release_restriction,
    seat_state,
    seat_stats,
    space_availability,
    space_stats,
)
from app.d_client import DClient, get_d_client
from app.shared.db import get_db
from app.shared.deps import (
    UserContext,
    get_current_user,
    require_permission,
    require_service_token,
)

router = APIRouter()


@router.get("/api/v1/spaces", response_model=SpacePage, tags=["spaces"])
def list_spaces_endpoint(
    department_id: int | None = None,
    category: str | None = None,
    user: UserContext = Depends(get_current_user),
    client: DClient = Depends(get_d_client),
) -> SpacePage:
    return SpacePage(**list_spaces(user, client, department_id, category))


@router.get(
    "/api/v1/spaces/{space_id}/seats",
    response_model=SeatPage,
    tags=["spaces"],
)
def list_seats_endpoint(
    space_id: int,
    start_at: datetime = Query(...),
    end_at: datetime = Query(...),
    socket_type: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    user: UserContext = Depends(get_current_user),
    client: DClient = Depends(get_d_client),
    db: Session = Depends(get_db),
) -> SeatPage:
    seats = list_bookable_seats(
        db, user, client, space_id, start_at, end_at, socket_type
    )
    total = len(seats)
    start = (page - 1) * page_size
    return SeatPage(
        items=[SeatOut(**seat) for seat in seats[start : start + page_size]],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.post(
    "/api/v1/bookings",
    response_model=BookingOut,
    status_code=201,
    tags=["bookings"],
)
def create_booking_endpoint(
    payload: CreateBookingRequest,
    request: Request,
    user: UserContext = Depends(require_permission("m1.booking.create")),
    client: DClient = Depends(get_d_client),
    audit: AuditClient = Depends(get_audit_client),
    db: Session = Depends(get_db),
) -> BookingOut:
    booking = create_booking(db, user, client, payload)
    emit_for_user(
        audit,
        user,
        action="m1.booking.create",
        object_type="booking",
        object_id=str(booking.id),
        request_id=request.state.request_id,
        change_summary={"seat_id": booking.seat_id, "space_id": booking.space_id},
    )
    return BookingOut.model_validate(booking)


@router.get("/api/v1/bookings/me", response_model=BookingPage, tags=["bookings"])
def list_my_bookings_endpoint(
    status: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    user: UserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BookingPage:
    items, total = list_my_bookings(db, user, status, page, page_size)
    return BookingPage(
        items=[BookingOut.model_validate(item) for item in items],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get("/api/v1/bookings/{booking_id}", response_model=BookingOut, tags=["bookings"])
def get_booking_endpoint(
    booking_id: int,
    user: UserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BookingOut:
    return BookingOut.model_validate(get_booking(db, user, booking_id))


@router.post(
    "/api/v1/bookings/{booking_id}/check-in",
    response_model=BookingOut,
    tags=["bookings"],
)
def check_in_endpoint(
    booking_id: int,
    payload: CheckinRequest,
    request: Request,
    user: UserContext = Depends(get_current_user),
    audit: AuditClient = Depends(get_audit_client),
    db: Session = Depends(get_db),
) -> BookingOut:
    booking = check_in(db, user, booking_id, payload.code)
    emit_for_user(
        audit,
        user,
        action="m1.booking.checkin",
        object_type="booking",
        object_id=str(booking.id),
        request_id=request.state.request_id,
    )
    return BookingOut.model_validate(booking)


@router.post(
    "/api/v1/bookings/{booking_id}/cancel",
    response_model=BookingOut,
    tags=["bookings"],
)
def cancel_booking_endpoint(
    booking_id: int,
    request: Request,
    user: UserContext = Depends(get_current_user),
    audit: AuditClient = Depends(get_audit_client),
    db: Session = Depends(get_db),
) -> BookingOut:
    booking = cancel_booking(db, user, booking_id)
    emit_for_user(
        audit,
        user,
        action="m1.booking.cancel",
        object_type="booking",
        object_id=str(booking.id),
        request_id=request.state.request_id,
    )
    return BookingOut.model_validate(booking)


@router.get(
    "/api/v1/spaces/{space_id}/checkin-code",
    response_model=CheckinCodeOut,
    tags=["admin"],
)
def get_checkin_code_endpoint(
    space_id: int,
    _user: UserContext = Depends(require_permission("m1.checkin.scan")),
    db: Session = Depends(get_db),
) -> CheckinCodeOut:
    return CheckinCodeOut.model_validate(get_checkin_code(db, space_id))


@router.get("/api/v1/admin/stats", response_model=StatsOut, tags=["admin"])
def stats_endpoint(
    from_at: datetime = Query(..., alias="from"),
    to_at: datetime = Query(..., alias="to"),
    user: UserContext = Depends(require_permission("m1.stats.read")),
    client: DClient = Depends(get_d_client),
    db: Session = Depends(get_db),
) -> StatsOut:
    rows = space_stats(db, user, client, from_at, to_at)
    return StatsOut(
        from_at=from_at,
        to_at=to_at,
        spaces=[SpaceStats(**row) for row in rows],
    )


@router.get(
    "/api/v1/admin/seat-stats",
    response_model=SeatStatsOut,
    tags=["admin"],
)
def seat_stats_endpoint(
    from_at: datetime = Query(..., alias="from"),
    to_at: datetime = Query(..., alias="to"),
    user: UserContext = Depends(require_permission("m1.stats.read")),
    client: DClient = Depends(get_d_client),
    db: Session = Depends(get_db),
) -> SeatStatsOut:
    rows = seat_stats(db, user, client, from_at, to_at)
    return SeatStatsOut(
        from_at=from_at,
        to_at=to_at,
        seats=[SeatStats(**row) for row in rows],
    )


@router.get(
    "/internal/v1/seats/{seat_id}/state",
    response_model=SeatStateOut,
    tags=["internal"],
)
def seat_state_endpoint(
    seat_id: int,
    space_id: int | None = None,
    _service: str = Depends(require_service_token),
    db: Session = Depends(get_db),
) -> SeatStateOut:
    data = seat_state(db, seat_id, space_id)
    return SeatStateOut(
        seat_id=data["seat_id"],
        bookable=data["bookable"],
        restrictions=[
            RestrictionOut.model_validate(item) for item in data["restrictions"]
        ],
    )


@router.get(
    "/internal/v1/spaces/{space_id}/active-bookings",
    response_model=list[BookingOut],
    tags=["internal"],
)
def active_bookings_endpoint(
    space_id: int,
    _service: str = Depends(require_service_token),
    db: Session = Depends(get_db),
) -> list[BookingOut]:
    return [
        BookingOut.model_validate(booking)
        for booking in active_bookings(db, space_id)
    ]


@router.get(
    "/internal/v1/spaces/{space_id}/availability",
    response_model=AvailabilityOut,
    tags=["internal"],
)
def availability_endpoint(
    space_id: int,
    start_at: datetime = Query(...),
    end_at: datetime = Query(...),
    _service: str = Depends(require_service_token),
    db: Session = Depends(get_db),
) -> AvailabilityOut:
    data = space_availability(db, space_id, start_at, end_at)
    return AvailabilityOut(
        space_id=data["space_id"],
        start_at=data["start_at"],
        end_at=data["end_at"],
        available=data["available"],
        active_restrictions=[
            RestrictionOut.model_validate(item)
            for item in data["active_restrictions"]
        ],
        active_bookings=[
            BookingOut.model_validate(item) for item in data["active_bookings"]
        ],
    )


@router.post(
    "/internal/v1/restrictions",
    response_model=RestrictionOut,
    status_code=201,
    tags=["internal"],
)
def create_restriction_endpoint(
    payload: RestrictionRequest,
    _service: str = Depends(require_service_token),
    db: Session = Depends(get_db),
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> RestrictionOut:
    _ = idempotency_key
    return RestrictionOut.model_validate(create_restriction(db, payload))


@router.delete(
    "/internal/v1/restrictions/{source}/{source_ref}",
    status_code=204,
    tags=["internal"],
)
def release_restriction_endpoint(
    source: str,
    source_ref: str,
    _service: str = Depends(require_service_token),
    db: Session = Depends(get_db),
) -> Response:
    release_restriction(db, source, source_ref)
    return Response(status_code=204)
