---
module: D
subdomain: notification
status: reviewed
source: openspec/changes/add-common-layer-foundation/specs/common-notification/spec.md (D-N01..N04)
---

# D 通知服务

## 范围

业务模块决定通知时机，D 负责受理、去重、投递、重试和结果查询。

## 需求

### REQ-D-009 通知受理与业务职责

**来源**：D-N01

**规则**

- 只接受有权限服务提交的通知。
- 通知包含事件 ID、收件人、类型、业务对象引用、内容和可选失效时间。
- 持久化后返回受理结果。
- D 不判断迟到、违约、审批或维修状态。

**验收标准**

- Given 业务服务提交有效通知，When 持久化成功，Then 返回通知 ID 与 `PENDING`。
- Given 普通用户令牌，When 调用通知受理接口，Then 返回 401 或 403。
- Given 通知已受理，When 查询状态，Then 返回 `PENDING` 而不是“已送达”。

**关联 API**：`POST /internal/v1/notifications`、`GET /api/v1/notifications/{id}`

### REQ-D-010 持久幂等与内容冲突

**来源**：D-N02

**规则**

- 按来源模块与事件 ID 去重。
- 相同事件相同内容返回原通知。
- 相同事件不同内容返回 409。
- 并发和重启不产生重复任务。

**验收标准**

- Given 同一事件并发提交两次，When 处理完成，Then 只有一条通知。
- Given 同一事件修改收件人后再次提交，When 处理，Then 返回 409。
- Given 服务重启后重试，When 事件已存在，Then 返回原通知 ID。

**关联 API**：`POST /internal/v1/notifications`

### REQ-D-011 重试、失效与可观测结果

**来源**：D-N03

**规则**

- 至少支持一种实际推送通道。
- 状态区分待投递、重试中、通道接收、失败和失效。
- 暂时失败有限重试，重启后继续。
- 永久失败或重试耗尽可查询并可告警。
- 失效通知不再尝试投递。

**验收标准**

- Given 通道暂时失败，When 服务重启后通道恢复，Then 继续投递并更新状态。
- Given 通道超时，When 结果未知，Then 记录不确定状态，不宣称送达。
- Given 通知已失效，When 重试任务执行，Then 不再投递。

**关联 API**：`GET /api/v1/notifications/{id}`

### REQ-D-012 通知访问限制

**来源**：D-N04

**规则**

- 收件人只能查询本人通知。
- 来源服务只能查询自身任务。
- 管理员按授权范围查询。
- 联系信息通过受限接口解析。

**验收标准**

- Given 学生 A 查询学生 B 的通知，When 使用已知通知 ID，Then 返回 403 且不泄露内容。
- Given 服务查询其他来源的任务，When 无授权，Then 拒绝。
- Given 管理员查询授权范围外的通知，When 请求，Then 返回受限结果。

**关联 API**：`GET /api/v1/me/notifications`、`GET /api/v1/notifications/{id}`
