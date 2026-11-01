from pydantic import BaseModel, ConfigDict, Field

from app.shared.serializers import UTCDateTime


class ApprovalStepOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    step_no: int
    approver_role: str
    approver_id: int | None
    decision: str
    comment: str | None
    deadline_at: UTCDateTime | None
    decided_at: UTCDateTime | None


class ApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    applicant_id: int
    space_id: int
    start_at: UTCDateTime
    end_at: UTCDateTime
    purpose: str
    expected_people: int | None
    status: str
    current_step: int
    steps: list[ApprovalStepOut]
    created_at: UTCDateTime


class ApplicationPage(BaseModel):
    items: list[ApplicationOut]
    page: int
    page_size: int
    total: int


class CreateApplicationRequest(BaseModel):
    space_id: int
    start_at: UTCDateTime
    end_at: UTCDateTime
    purpose: str = Field(min_length=1, max_length=200)
    expected_people: int | None = Field(default=None, ge=1)


class DecisionRequest(BaseModel):
    comment: str | None = Field(default=None, max_length=500)


class ApprovalFlowIn(BaseModel):
    space_id: int | None = None
    steps: list[str] = Field(min_length=1)


class ApprovalFlowOut(BaseModel):
    space_id: int | None
    steps: list[str]
