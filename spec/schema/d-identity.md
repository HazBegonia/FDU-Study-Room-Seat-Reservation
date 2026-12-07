# D 身份与权限数据库结构（campus_d.identity）

- 状态：待小组评审
- 维护组：M2 组（ADR-0002）
- 迁移目录：`migrations/versions/d/`
- 相关迁移：`0001_initial` ~ `0005_registration_pending_unique`

## 表清单

| 表 | 用途 |
|---|---|
| `departments` | 院系 |
| `users` | 本地账号 |
| `roles` | 角色 |
| `permissions` | 权限点 |
| `role_permissions` | 角色与权限点关联 |
| `user_roles` | 用户角色授权，带范围 |
| `user_sessions` | 登录会话 |
| `registration_requests` | 自助注册申请与审批记录 |

## departments

| 字段 | 类型 | 空 | 说明 |
|---|---|---|---|
| `id` | BIGINT | 否 | 主键，自增 |
| `code` | VARCHAR(64) | 否 | 院系编码，如 `CS` |
| `name` | VARCHAR(128) | 否 | 院系名称 |
| `created_at` | DATETIME | 否 | 应用默认 UTC 当前时间 |

**唯一约束**：`(code)`。

**说明**：当前表只有 `created_at`，没有 `updated_at`。

## users

| 字段 | 类型 | 空 | 说明 |
|---|---|---|---|
| `id` | BIGINT | 否 | 主键，自增 |
| `username` | VARCHAR(64) | 否 | 登录名 |
| `password_hash` | VARCHAR(255) | 否 | Argon2 密码哈希，不保存明文 |
| `display_name` | VARCHAR(128) | 否 | 显示名称 |
| `department_id` | BIGINT | 是 | 关联 `departments.id` |
| `status` | VARCHAR(16) | 否 | 应用默认 `ENABLED` |
| `created_at` | DATETIME | 否 | 应用默认 UTC 当前时间 |
| `updated_at` | DATETIME | 否 | 应用默认 UTC 当前时间 |

**外键**：`department_id -> departments.id`。

**唯一约束**：`(username)`。

**状态取值**：`ENABLED`、`DISABLED`。账号停用后旧会话立即失效。

## roles

| 字段 | 类型 | 空 | 说明 |
|---|---|---|---|
| `id` | BIGINT | 否 | 主键，自增 |
| `code` | VARCHAR(64) | 否 | 角色代码，如 `student`、`room_admin` |
| `name` | VARCHAR(128) | 否 | 角色名称 |

**唯一约束**：`(code)`。

## permissions

| 字段 | 类型 | 空 | 说明 |
|---|---|---|---|
| `id` | BIGINT | 否 | 主键，自增 |
| `code` | VARCHAR(128) | 否 | 权限点代码，如 `m1.booking.create` |
| `name` | VARCHAR(128) | 否 | 权限名称 |
| `module` | VARCHAR(16) | 否 | 所属模块，如 `M1`、`D` |

**唯一约束**：`(code)`。

## role_permissions

| 字段 | 类型 | 空 | 说明 |
|---|---|---|---|
| `role_id` | BIGINT | 否 | 联合主键，关联 `roles.id` |
| `permission_id` | BIGINT | 否 | 联合主键，关联 `permissions.id` |

**外键**：`role_id -> roles.id`、`permission_id -> permissions.id`。

## user_roles

| 字段 | 类型 | 空 | 说明 |
|---|---|---|---|
| `id` | BIGINT | 否 | 主键，自增 |
| `user_id` | BIGINT | 否 | 关联 `users.id` |
| `role_id` | BIGINT | 否 | 关联 `roles.id` |
| `scope_type` | VARCHAR(16) | 否 | 应用默认 `global` |
| `scope_id` | BIGINT | 是 | 院系或空间 ID；全局范围为空 |
| `created_at` | DATETIME | 否 | 应用默认 UTC 当前时间 |

**外键**：`user_id -> users.id`、`role_id -> roles.id`。

**范围取值**：`global`、`department`、`space`。

**说明**

- 当前没有对 `(user_id, role_id, scope_type, scope_id)` 建唯一约束，重复分配同一角色会产生多条授权记录。
- 按 ADR-0004，本期 `room_admin` 使用 `global` 范围，不按院系或空间拆分管理员。

## user_sessions

| 字段 | 类型 | 空 | 说明 |
|---|---|---|---|
| `id` | BIGINT | 否 | 主键，自增 |
| `user_id` | BIGINT | 否 | 关联 `users.id` |
| `token_hash` | VARCHAR(64) | 否 | 令牌 SHA-256 哈希，不保存明文令牌 |
| `expires_at` | DATETIME | 否 | 过期时间，UTC |
| `revoked_at` | DATETIME | 是 | 退出/撤销时间 |
| `created_at` | DATETIME | 否 | 应用默认 UTC 当前时间 |

**外键**：`user_id -> users.id`。

**唯一约束**：`(token_hash)`。

**说明**：退出、过期、账号停用后，旧令牌校验都会失败。

## registration_requests

| 字段 | 类型 | 空 | 说明 |
|---|---|---|---|
| `id` | BIGINT | 否 | 主键，自增 |
| `username` | VARCHAR(64) | 否 | 申请登录名，服务层按小写去重 |
| `password_hash` | VARCHAR(255) | 否 | Argon2 密码哈希，不保存明文 |
| `display_name` | VARCHAR(128) | 否 | 申请人姓名 |
| `department_id` | BIGINT | 是 | 关联 `departments.id` |
| `status` | VARCHAR(16) | 否 | `PENDING`、`APPROVED`、`REJECTED` |
| `pending_username` | VARCHAR(64) | 是 | 生成列：`PENDING` 时等于 `username`，否则为 `NULL` |
| `review_note` | VARCHAR(255) | 是 | 审批备注或驳回原因 |
| `reviewed_by` | BIGINT | 是 | 审核管理员，关联 `users.id` |
| `reviewed_at` | DATETIME | 是 | 审核时间，UTC |
| `created_at` | DATETIME | 否 | 申请时间，UTC |
| `updated_at` | DATETIME | 否 | 最后更新时间，UTC |

**外键**：`department_id -> departments.id`、`reviewed_by -> users.id`。

**索引**：`status`、`username`；`pending_username` 唯一索引 `uq_registration_pending_username`，保证同一用户名最多一份待审核申请。

**说明**：审批通过时在同一事务内创建 `users` 记录、授予 `student` 角色并写入审计事件；申请记录保留，用于追溯审批过程。

## 变更记录

| 日期 | 变更 | 依据 | 评审 |
|---|---|---|---|
| 2026-11-04 | 首次按当前模型和迁移整理 | `migrations/versions/d/0001_initial.py`、`app/identity/models.py` | 待小组评审 |
| 2026-12-02 | 增加自助注册申请与审批表 | `migrations/versions/d/0004_registration_requests.py`、`app/identity/models.py` | 待小组评审 |
| 2026-12-02 | 增加待审核用户名唯一约束 | `migrations/versions/d/0005_registration_pending_unique.py`、`app/identity/models.py` | 待小组评审 |
