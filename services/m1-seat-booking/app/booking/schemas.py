from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.shared.serializers import UTCDateTime


class SpaceOut(BaseModel):
    id: int
    code: str
    name: str
    department_id: int | None
    category: str
    status: str


class SpacePage(BaseModel):
    items: list[SpaceOut]
    page: int
    page_size: int
    total: int


class SeatOut(BaseModel):
    id: int
    space_id: int
    code: str
    socket_types: list[str]
    status: str
    bookable: bool


class SeatPage(BaseModel):
    items: list[SeatOut]
    page: int
    page_size: int
    total: int


class BookingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    seat_id: int
    space_id: int
    user_id: int
    start_at: UTCDateTime
    end_at: UTCDateTime
    status: str
    checked_in_at: UTCDateTime | None
    created_at: UTCDateTime


class BookingPage(BaseModel):
    items: list[BookingOut]
    page: int
    page_size: int
    total: int


class CreateBookingRequest(BaseModel):
    seat_id: int
    start_at: UTCDateTime
    end_at: UTCDateTime


class CheckinRequest(BaseModel):
    code: str = Field(min_length=4, max_length=8)


class CheckinCodeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    space_id: int
    code: str
    valid_date: date


class SpaceStats(BaseModel):
    space_id: int
    bookings: int
    violations: int
    utilization: float = Field(ge=0, le=1)


class StatsOut(BaseModel):
    from_at: UTCDateTime
    to_at: UTCDateTime
    spaces: list[SpaceStats]


class SeatStats(BaseModel):
    seat_id: int
    space_id: int
    bookings: int
    violations: int
    utilization: float = Field(ge=0, le=1)


class SeatStatsOut(BaseModel):
    from_at: UTCDateTime
    to_at: UTCDateTime
    seats: list[SeatStats]


class RestrictionRequest(BaseModel):
    source: Literal["M2_ROOM", "M3_REPAIR"]
    source_ref: str = Field(min_length=1, max_length=64)
    scope_type: Literal["space", "seat"] = "space"
    scope_id: int
    start_at: UTCDateTime | None = None
    end_at: UTCDateTime | None = None


class RestrictionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source: str
    source_ref: str
    scope_type: str
    scope_id: int
    start_at: UTCDateTime | None
    end_at: UTCDateTime | None
    status: str
    released_at: UTCDateTime | None


class SeatStateOut(BaseModel):
    seat_id: int
    bookable: bool
    restrictions: list[RestrictionOut]


class AvailabilityOut(BaseModel):
    space_id: int
    start_at: UTCDateTime
    end_at: UTCDateTime
    available: bool
    active_restrictions: list[RestrictionOut]
    active_bookings: list[BookingOut] = []
