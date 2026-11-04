from pydantic import BaseModel, ConfigDict, Field

from app.identity.models import Role, User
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
