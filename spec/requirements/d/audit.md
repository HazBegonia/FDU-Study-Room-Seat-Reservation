---
module: D
subdomain: audit
status: reviewed
source: openspec/changes/add-common-layer-foundation/specs/common-audit/spec.md (D-A01..A04)
---

# D 操作审计

## 范围

记录关键操作的执行主体、对象、时间与结果，支持受限检索，并保证已成功变更的审计证据不静默丢失。

## 需求

### REQ-D-013 来源可信且可去重的审计事件

**来源**：D-A01

**规则**

- 事件包含事件 ID、可信来源、操作者类型与 ID、动作、对象 ID、发生时间、结果、变更摘要和 `request_id`。
- 操作者类型取 `USER`、`SERVICE`、`SYSTEM` 或 `PUBLIC`；`PUBLIC` 用于未登录的公开提交，例如自助注册申请。
- 记录接收时间。
- 相同来源与事件 ID 的相同内容去重，内容不同返回冲突。
- 业务调用者不能修改或删除已接收事件。

**验收标准**

- Given 同一事件重复提交，When 内容相同，Then 只产生一条记录。
- Given 同一事件 ID 不同内容，When 提交，Then 返回 409。
- Given 业务服务伪装其他来源，When 提交，Then 拒绝。

**关联 API**：`POST /internal/v1/audit/events`

### REQ-D-014 业务变更与审计证据可靠保存

**来源**：D-A02

**规则**

- D 侧受审计的权限和主数据变更，在返回成功前持久保存审计事实或待投递事件。
- 无法保存证据时拒绝业务变更。
- 审计接收端暂时不可用不导致已成功变更的证据丢失。

**验收标准**

- Given 业务变更成功但审计接收端失败，When 恢复后，Then 待投递事件被发送。
- Given 无法保存待投递事件，When 请求变更，Then 业务不提交且返回失败。
- Given 审计事件已成功接收，When 业务回滚，Then 事件仍可追溯。

**关联 API**：D 内部业务接口、`POST /internal/v1/audit/events`

### REQ-D-015 受限检索与数据最小化

**来源**：D-A03

**规则**

- 按授权范围提供操作者、动作、对象和时间的分页检索。
- 不保存密码、令牌、完整凭据或非必要个人数据。
- 变更摘要使用允许字段。
- 普通学生无全局审计查询权限。

**验收标准**

- Given 事件摘要包含密码或令牌，When 提交，Then 拒绝或剔除字段，持久记录与日志均不含敏感值。
- Given 普通学生请求全局审计，When 调用，Then 返回 403。
- Given 管理员查询范围外记录，When 调用，Then 不返回范围外数据。

**关联 API**：`GET /api/v1/audit/events`

### REQ-D-016 审计不能替代座位来源事实

**来源**：D-A04

**规则**

- 审计事件关联业务对象与来源。
- 审计日志不是 M1 当前占用状态的唯一数据源。
- M1 保存来源模块、来源业务编号和限制生命周期。

**验收标准**

- Given 某工单解除限制但同空间仍有其他工单，When 查询审计，Then 能看到解除操作。
- Given 查询座位状态，When 审计记录存在，Then M1 的其他来源事实仍有效。
- Given 审计服务不可用，When 查询座位，Then 座位状态不依赖审计日志计算。

**关联 API**：`GET /api/v1/audit/events`、M1 内部状态接口
