from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from app.shared.serializers import UTCDateTime


class SpaceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    department_id: int | None
    category: str
    status: str
    version: int
    created_at: UTCDateTime
    updated_at: UTCDateTime


class SpacePage(BaseModel):
    items: list[SpaceOut]
    page: int
    page_size: int
    total: int


class CreateSpaceRequest(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=128)
    department_id: int | None = None
    category: str = "public"


class UpdateSpaceRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    department_id: int | None = None
    category: str | None = None
    status: str | None = None
    version: int


class SeatOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    space_id: int
    code: str
    socket_types: list[str]
    status: str
    version: int
    created_at: UTCDateTime
    updated_at: UTCDateTime


class SeatPage(BaseModel):
    items: list[SeatOut]
    page: int
    page_size: int
    total: int


class CreateSeatRequest(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    socket_types: list[str] = []


class UpdateSeatRequest(BaseModel):
    code: str | None = Field(default=None, min_length=1, max_length=64)
    socket_types: list[str] | None = None
    status: str | None = None
    version: int


class OpenRuleIn(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    weekday: int = Field(ge=1, le=7)
    open_time: str = Field(pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
    close_time: str = Field(pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
    valid_from: date | None = None
    valid_to: date | None = None


class OpenExceptionIn(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    date: date
    is_closed: bool = False
    open_time: str | None = Field(default=None, pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
    close_time: str | None = Field(default=None, pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")


class OpenRulesRequest(BaseModel):
    timezone: str = "Asia/Shanghai"
    rules: list[OpenRuleIn] = []
    exceptions: list[OpenExceptionIn] = []


class OpenRulesOut(OpenRulesRequest):
    space_id: int
