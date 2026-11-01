from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.shared.serializers import UTCDateTime


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_type: str
    actor_id: int | None
    note: str | None
    created_at: UTCDateTime


class RatingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    order_id: int
    score: int
    comment: str | None
    created_at: UTCDateTime


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    reporter_id: int
    space_id: int
    seat_id: int | None
    description: str
    status: str
    priority: str
    assignee_id: int | None
    assigned_at: UTCDateTime | None
    started_at: UTCDateTime | None
    completed_at: UTCDateTime | None
    accepted_at: UTCDateTime | None
    created_at: UTCDateTime
    events: list[EventOut] = []
    rating: RatingOut | None = None


class OrderPage(BaseModel):
    items: list[OrderOut]
    page: int
    page_size: int
    total: int


class CreateOrderRequest(BaseModel):
    space_id: int
    seat_id: int | None = None
    description: str = Field(min_length=1, max_length=500)
    priority: Literal["LOW", "NORMAL", "HIGH"] = "NORMAL"


class AssignRequest(BaseModel):
    assignee_id: int


class CompleteRequest(BaseModel):
    note: str | None = Field(default=None, max_length=500)


class AcceptRequest(BaseModel):
    comment: str | None = Field(default=None, max_length=500)


class RateRequest(BaseModel):
    score: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=500)
