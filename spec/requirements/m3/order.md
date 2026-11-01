---
module: M3
status: reviewed
source: docs/m3/需求草案.md
---

# M3 物业报修工单

## 范围

学生或教师上报故障，管理员派单，维修人员处理；维修中下架该空间座位，验收后恢复，支持超时升级和评价。

## 角色

- 学生/教师：上报、查看、验收本人上报的工单、评价。
- 物业报修人员（`repair_staff`）：接单、开始维修、提交完工。
- 运营管理员（`operations_admin`）：只读查看工单与统计。
- 超级系统管理员（`super_admin`）：派单、超时升级、验收、查看全部工单。

## 需求

### REQ-M3-001 故障上报

**规则**

- 上报时选择空间，可选具体座位。
- 故障描述必填，长度为 1–500 字。
- 提交后状态为 `REPORTED`。

**验收标准**

- Given 学生填写空间和描述，When 提交，Then 创建工单并返回 `REPORTED`。
- Given 描述为空，When 提交，Then 返回 422 `VALIDATION_ERROR`。
- Given 空间不存在，When 提交，Then 返回 404 `SPACE_NOT_FOUND`。

**关联 API**：`POST /api/v1/orders`

### REQ-M3-002 派单

**规则**

- 只有具备 `m3.order.assign` 的用户可以派单。
- 派单记录维修人员与派单时间。
- 已派单的工单不能再次派单。

**验收标准**

- Given `REPORTED` 工单，When 管理员指派维修人员，Then 状态为 `ASSIGNED`。
- Given 已 `ASSIGNED` 的工单，When 再次派单，Then 返回 409 `ALREADY_ASSIGNED`。
- Given 维修人员，When 尝试派单，Then 返回 403 `FORBIDDEN`。

**关联 API**：`POST /api/v1/orders/{id}/assign`

### REQ-M3-003 维修中下架

**规则**

- 维修人员开始维修时，写入 M1 `M3_REPAIR` 来源限制。
- 限制范围为该空间全部座位，`source_ref` 为工单 ID。
- 写入失败时不得标记 `IN_PROGRESS`。
- 空间存在未完成的个人预约时，开始维修返回 409 `SPACE_HAS_BOOKINGS`，必须先处理已有预约。

**验收标准**

- Given `ASSIGNED` 工单，When 维修人员开始维修，Then 状态为 `IN_PROGRESS`，该空间座位不可预约。
- Given M1 返回 503，When 开始维修，Then 状态保持 `ASSIGNED` 并返回 503。
- Given 重复开始维修，When 使用相同幂等键，Then 只写入一条限制。
- Given 超级管理员不是被派单的维修人员，When 调用开始维修，Then 返回 403。
- Given 空间存在未完成的个人预约，When 维修人员开始维修，Then 返回 409 `SPACE_HAS_BOOKINGS` 且不写入限制。

**关联 API**：`POST /api/v1/orders/{id}/start`

### REQ-M3-004 超时升级

**规则**

- `REPORTED` 超过 `assign_timeout_hours` 未派单，触发升级。
- `ASSIGNED` 或 `IN_PROGRESS` 超过 `process_timeout_hours` 未推进，触发升级。
- 升级写入 `ESCALATED` 事件并通知超级系统管理员。

**验收标准**

- Given 工单超过派单时限，When 定时任务执行，Then 生成升级事件。
- Given 同一工单同一阶段已升级，When 任务再次执行，Then 不重复升级。

**关联 API**：内部定时任务

### REQ-M3-005 完工提交

**规则**

- 只有派给自己的维修人员可以提交完工。
- 提交后状态为 `COMPLETED`，等待验收。

**验收标准**

- Given `IN_PROGRESS` 工单，When 维修人员提交完工，Then 状态为 `COMPLETED`。
- Given 非派单维修人员，When 提交完工，Then 返回 403 `FORBIDDEN`。
- Given 未开始的工单，When 提交完工，Then 返回 409 `INVALID_STATE`。
- Given 超级管理员不是被派单的维修人员，When 提交完工，Then 返回 403。

**关联 API**：`POST /api/v1/orders/{id}/complete`

### REQ-M3-006 验收恢复

**规则**

- 上报人或具备 `m3.order.accept_all` 的用户可以验收。
- 验收通过后状态为 `ACCEPTED`，调用 M1 释放本工单限制。
- 释放失败时不得标记验收成功。

**验收标准**

- Given `COMPLETED` 工单，When 上报人验收，Then 状态为 `ACCEPTED`，该空间限制解除。
- Given M1 返回 503，When 验收，Then 状态保持 `COMPLETED` 并返回 503。
- Given 非上报人且无全量验收权限，When 验收，Then 返回 403。

**关联 API**：`POST /api/v1/orders/{id}/accept`

### REQ-M3-007 评价

**规则**

- 验收通过后，上报人可评分 1–5 并留言。
- 每个工单只能评价一次。

**验收标准**

- Given `ACCEPTED` 工单，When 上报人评 5 分，Then 状态为 `RATED`。
- Given 已评价的工单，When 再次评价，Then 返回 409 `ALREADY_RATED`。
- Given 未验收的工单，When 评价，Then 返回 409 `INVALID_STATE`。

**关联 API**：`POST /api/v1/orders/{id}/rate`

### REQ-M3-008 多工单

**规则**

- 同一空间可以同时存在多张维修中工单。
- 每张工单独立写入和释放限制。
- 只有全部工单解除后，座位才恢复可约。

**验收标准**

- Given 同一空间两张 `IN_PROGRESS` 工单，When 第一张验收，Then 座位仍不可约。
- Given 第二张也验收，When 查询座位，Then 座位恢复可约。
- Given M2 占用同时存在，When 两张维修工单都验收，Then M2 占用仍生效。

**关联 API**：内部调用 M1

### REQ-M3-009 取消

**规则**

- 上报人可在派单前取消。
- 管理员可取消任意未完成工单。
- 已开始的工单取消时释放本工单限制。

**验收标准**

- Given `REPORTED` 工单，When 上报人取消，Then 状态为 `CANCELLED`。
- Given `IN_PROGRESS` 工单，When 管理员取消，Then 状态为 `CANCELLED` 且限制释放。
- Given 已验收的工单，When 取消，Then 返回 409 `INVALID_STATE`。

**关联 API**：`POST /api/v1/orders/{id}/cancel`

### REQ-M3-010 幂等

**规则**

- 重复开始维修、重复验收不产生重复下架或重复恢复。
- 写回使用固定 `Idempotency-Key`。

**验收标准**

- Given 已开始的工单，When 重复调用开始，Then 返回 409 或首次结果，不新增限制。
- Given 已验收的工单，When 重复验收，Then 不重复释放其他来源。

**关联 API**：状态变更与写回接口

## 不在范围内

- 维修备件库存
- 图片与视频附件
- 外部物业系统对接

## 待确认

- 派单与处理超时的默认值。
- 管理员能否代上报人验收。
