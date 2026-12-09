from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.shared.serializers import UTCDateTime


class AuditEventRequest(BaseModel):
    event_id: str = Field(min_length=1, max_length=128)
    source: str = Field(min_length=1, max_length=32)
    actor_type: Literal["USER", "SERVICE", "SYSTEM", "PUBLIC"]
    actor_id: str = Field(min_length=1, max_length=64)
    action: str = Field(min_length=1, max_length=64)
    object_type: str = Field(min_length=1, max_length=48)
    object_id: str = Field(min_length=1, max_length=64)
    result: Literal["SUCCESS", "FAILURE"]
    change_summary: dict = Field(default_factory=dict)
    request_id: str = Field(default="", max_length=64)
    occurred_at: UTCDateTime


class AuditEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_id: str
    source: str
    actor_type: str
    actor_id: str
    action: str
    object_type: str
    object_id: str
    result: str
    change_summary: dict
    request_id: str
    occurred_at: UTCDateTime
    received_at: UTCDateTime


class AuditEventPage(BaseModel):
    items: list[AuditEventOut]
    page: int
    page_size: int
    total: int
