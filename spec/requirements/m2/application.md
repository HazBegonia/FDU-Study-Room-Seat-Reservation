---
module: M2
status: reviewed
source: docs/m2/需求草案.md
---

# M2 整教室预约与审批

## 范围

学生或教师提交整教室申请，教室管理员按配置的层级审批；最终批准后占用该空间全部座位，驳回、超时或撤销后回滚。

## 角色

- 学生/教师：提交申请、查看状态、取消。
- 教室管理员（`room_admin`）：审批申请。
- 运营管理员（`operations_admin`）：只读查看申请与进度。
- 超级系统管理员（`super_admin`）：配置审批流程与系统参数。

## 需求

### REQ-M2-001 申请权限门槛

**规则**

- 只有具备 `m2.application.create` 的用户可以提交申请。
- 审批人不能审批自己提交的申请。

**验收标准**

- Given 无权限用户，When 提交申请，Then 返回 403 `FORBIDDEN`。
- Given 管理员提交申请，When 该管理员尝试审批自己的申请，Then 返回 403 `SELF_APPROVAL_FORBIDDEN`。

**关联 API**：`POST /api/v1/applications`、`POST /api/v1/applications/{id}/approve`

### REQ-M2-002 提交申请

**规则**

- 申请包含空间、起止时间、用途、预计人数。
- 时间必须整点，结束晚于开始，且不早于当前时间。
- 申请区间左闭右开 `[start_at, end_at)`。

**验收标准**

- Given 学生提交 14:00–16:00 的申请，When 参数合法，Then 创建成功并进入 `PENDING`。
- Given 提交 14:30 开始的申请，When 提交，Then 返回 422 `TIME_RANGE_INVALID`。
- Given 提交过去时间的申请，When 提交，Then 返回 422 `TIME_RANGE_INVALID`。

**关联 API**：`POST /api/v1/applications`

### REQ-M2-003 多级审批

**规则**

- 按空间的 `approval_flow` 生成审批步骤。
- 默认一级审批，可按空间配置为多级。
- 当前步骤批准后进入下一步；最后一步批准后申请为 `APPROVED`。
- 审批记录包含审批人、意见、时间。

**验收标准**

- Given 两级审批，When 第一级批准，Then 状态仍为 `PENDING`，当前步骤变为 2。
- Given 两级审批，When 第二级批准，Then 状态为 `APPROVED`，并写入 M1 占用。
- Given 非当前审批人，When 调用审批，Then 返回 403 `NOT_CURRENT_APPROVER`。

**关联 API**：`POST /api/v1/applications/{id}/approve`

### REQ-M2-004 审批驳回

**规则**

- 任一级驳回后申请终止，状态为 `REJECTED`。
- 驳回不写入占用；若已写入占用则释放。

**验收标准**

- Given 第一级审批，When 驳回，Then 状态为 `REJECTED`，M1 无占用。
- Given 最终批准后管理员撤销，When 撤销，Then 状态为 `CANCELLED` 并释放占用。

**关联 API**：`POST /api/v1/applications/{id}/reject`、`POST /api/v1/applications/{id}/cancel`

### REQ-M2-005 超时自动撤销

**规则**

- 每个审批步骤有 `deadline_at`，默认 24 小时。
- 超过截止时间未处理，申请变为 `EXPIRED`，释放占用。

**验收标准**

- Given 截止时间为 18:00，When 18:01 仍未审批，Then 状态为 `EXPIRED`。
- Given 申请已过期，When 审批人再次审批，Then 返回 409 `INVALID_STATE`。

**关联 API**：内部定时任务

### REQ-M2-006 占用写回

**规则**

- 最终批准后调用 M1 `POST /internal/v1/restrictions`。
- 请求包含 `source=M2_ROOM`、`source_ref=申请 ID`、`scope_type=space`、`scope_id`、起止时间。
- 写回失败时不得标记批准成功。

**验收标准**

- Given 最终批准，When M1 返回 201，Then 申请为 `APPROVED`。
- Given M1 返回 503，When 写回失败，Then 申请保持 `PENDING`，返回 503，由重试任务再次执行。
- Given 重复写回同一申请，When 使用相同 `Idempotency-Key`，Then 只产生一条占用。

**关联 API**：内部调用 M1

### REQ-M2-007 回滚

**规则**

- 驳回、超时、撤销时调用 M1 `DELETE /internal/v1/restrictions/M2_ROOM/{application_id}`。
- 只释放本申请来源的限制。

**验收标准**

- Given 申请批准后撤销，When 释放成功，Then 该空间仅剩其他来源的限制。
- Given 同一空间还有 M3 维修限制，When M2 申请撤销，Then 维修限制仍生效。

**关联 API**：内部调用 M1

### REQ-M2-008 状态查询与撤销

**规则**

- 申请人可查看本人申请与审批进度。
- 批准前申请人可撤销；批准后撤销需管理员权限。

**验收标准**

- Given 申请人查看本人申请，When 请求详情，Then 返回步骤与当前状态。
- Given 非申请人查看他人申请，When 无审批权限，Then 返回 403。

**关联 API**：`GET /api/v1/applications/me`、`GET /api/v1/applications/{id}`、`POST /api/v1/applications/{id}/cancel`

### REQ-M2-009 幂等

**规则**

- 重复审批同一申请不重复推进步骤。
- 重复写回不产生重复占用。

**验收标准**

- Given 已批准的申请，When 再次调用批准，Then 返回 409 `INVALID_STATE`。
- Given 同一申请重复写回，When 使用固定幂等键，Then 只存在一条 `M2_ROOM` 限制。

**关联 API**：审批与写回接口

## 不在范围内

- 跨校区教室借用
- 收费与押金
- 微信通知

## 待确认

- 默认审批层级与超时时间。
- 批准后撤销是否需要管理员确认。
