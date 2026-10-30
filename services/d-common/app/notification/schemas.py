from pydantic import BaseModel, ConfigDict, Field

from app.shared.serializers import UTCDateTime


class NotificationRequest(BaseModel):
    event_id: str = Field(min_length=1, max_length=128)
    source: str = Field(min_length=1, max_length=32)
    recipient_id: int
    recipient_address: str | None = Field(default=None, max_length=255)
    type: str = Field(min_length=1, max_length=48)
    object_type: str | None = Field(default=None, max_length=48)
    object_id: str | None = Field(default=None, max_length=64)
    content: dict = Field(default_factory=dict)
    expires_at: UTCDateTime | None = None


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_id: str
    source: str
    recipient_id: int
    type: str
    object_type: str | None
    object_id: str | None
    content: dict
    status: str
    attempts: int
    created_at: UTCDateTime
    updated_at: UTCDateTime


class NotificationPage(BaseModel):
    items: list[NotificationOut]
    page: int
    page_size: int
    total: int
