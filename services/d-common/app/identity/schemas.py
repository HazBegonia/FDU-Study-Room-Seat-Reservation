from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.identity.models import RegistrationRequest, Role, User
from app.shared.serializers import UTCDateTime


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class DepartmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str


class RoleSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    scope_type: str
    scope_id: int | None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    display_name: str
    department_id: int | None
    status: str
    roles: list[RoleSummary] = []

    @classmethod
    def from_user(cls, user: User) -> "UserOut":
        return cls(
            id=user.id,
            username=user.username,
            display_name=user.display_name,
            department_id=user.department_id,
            status=user.status,
            roles=[
                RoleSummary(
                    id=link.role.id,
                    code=link.role.code,
                    name=link.role.name,
                    scope_type=link.scope_type,
                    scope_id=link.scope_id,
                )
                for link in user.role_links
                if link.role is not None
            ],
        )


class SessionOut(BaseModel):
    token: str
    token_type: str = "Bearer"
    expires_at: UTCDateTime
    user: UserOut


class UserPage(BaseModel):
    items: list[UserOut]
    page: int
    page_size: int
    total: int


class CreateUserRequest(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=1, max_length=128)
    department_id: int | None = None


class UpdateUserRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=128)
    department_id: int | None = None
    status: str | None = None


class PermissionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    name: str
    module: str


class RoleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    permissions: list[PermissionOut] = []

    @classmethod
    def from_role(cls, role: "Role") -> "RoleOut":
        return cls(
            id=role.id,
            code=role.code,
            name=role.name,
            permissions=[
                PermissionOut.model_validate(link.permission)
                for link in role.permission_links
                if link.permission is not None
            ],
        )


class CreateRoleRequest(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=128)
    permission_codes: list[str] = []


class RolePermissionsRequest(BaseModel):
    permission_codes: list[str]


class AssignRoleRequest(BaseModel):
    role_id: int
    scope_type: str = "global"
    scope_id: int | None = None


class IntrospectRequest(BaseModel):
    token: str


class ScopeOut(BaseModel):
    scope_type: str
    scope_id: int | None


class IntrospectResponse(BaseModel):
    valid: bool
    user_id: int | None = None
    department_id: int | None = None
    roles: list[str] = []
    permissions: list[str] = []
    scopes: list[ScopeOut] = []
    expires_at: UTCDateTime | None = None


class RegistrationCreateRequest(BaseModel):
    username: str = Field(
        min_length=3,
        max_length=64,
        pattern=r"^[A-Za-z0-9_.-]+$",
    )
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=1, max_length=128)
    department_id: int

    @field_validator("username", "display_name")
    @classmethod
    def strip_text(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("不能为空")
        return stripped

    @field_validator("password")
    @classmethod
    def password_strength(cls, value: str) -> str:
        if not any(char.isalpha() for char in value):
            raise ValueError("密码需要包含至少一个字母")
        if not any(char.isdigit() for char in value):
            raise ValueError("密码需要包含至少一个数字")
        return value


class RegistrationRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    display_name: str
    department_id: int | None
    department_name: str | None = None
    status: str
    review_note: str | None
    created_at: UTCDateTime
    reviewed_at: UTCDateTime | None

    @classmethod
    def from_request(cls, request: RegistrationRequest) -> "RegistrationRequestOut":
        return cls(
            id=request.id,
            username=request.username,
            display_name=request.display_name,
            department_id=request.department_id,
            department_name=request.department.name if request.department else None,
            status=request.status,
            review_note=request.review_note,
            created_at=request.created_at,
            reviewed_at=request.reviewed_at,
        )


class RegistrationPage(BaseModel):
    items: list[RegistrationRequestOut]
    page: int
    page_size: int
    total: int


class RegistrationSubmittedOut(BaseModel):
    request_id: int
    status: str
    message: str


class ApproveRegistrationRequest(BaseModel):
    note: str | None = Field(default=None, max_length=255)


class RejectRegistrationRequest(BaseModel):
    reason: str = Field(min_length=2, max_length=255)

    @field_validator("reason")
    @classmethod
    def strip_reason(cls, value: str) -> str:
        stripped = value.strip()
        if len(stripped) < 2:
            raise ValueError("驳回原因至少 2 个字")
        return stripped


class RegistrationOptionsOut(BaseModel):
    departments: list[DepartmentOut]
    password_min_length: int = 8
    password_rule: str = "至少 8 位，且同时包含字母和数字"
