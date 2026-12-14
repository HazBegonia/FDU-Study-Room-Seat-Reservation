---
module: D
subdomain: catalog
status: reviewed
source: openspec/changes/add-common-layer-foundation/specs/common-space-catalog/spec.md (D-R01..R04)
---

# D 空间与座位主数据

## 范围

空间、座位、院系归属、开放规则、插座属性和行政启停。

## 需求

### REQ-D-005 稳定标识与座位属性

**来源**：D-R01

**规则**

- 每个空间和座位有全局唯一、不复用的 ID。
- 座位属于一个有效空间，同一空间内座位编号唯一。
- 座位可同时具有固定插座和移动导轨插座。
- 座位可以没有插座标记，表示普通座位。
- 已有业务引用后不提供物理删除。

**验收标准**

- Given 同一空间重复创建相同座位编号，When 提交，Then 返回 409。
- Given 座位同时具有两种插座，When 按任一类型筛选，Then 都能找到该座位。
- Given 座位没有任何插座标记，When 按普通座位筛选，Then 返回该座位。
- Given 座位已被预约，When 请求删除，Then 拒绝或仅停用。

**关联 API**：`POST /api/v1/spaces/{space_id}/seats`、`GET /api/v1/seats`

### REQ-D-006 开放规则与日期例外

**来源**：D-R02

**规则**

- 开放规则包含业务时区、适用日期和开放时段。
- 周期规则、特殊日期和跨日边界的优先级在共享契约中明确。
- 没有有效规则时不默认开放。
- 新建空间时由系统自动写入默认开放规则：周一至周五 08:00–22:00，周六、周日 09:00–21:00；管理员可通过 `PUT /api/v1/spaces/{id}/open-rules` 覆盖。

**验收标准**

- Given 某日期配置为关闭，When 查询开放信息，Then 所有消费者得到关闭结果。
- Given 目标日期没有规则，When 查询，Then 不得解释为全天开放。
- Given 跨日开放规则，When 查询相邻日期，Then 边界处理一致。
- Given 管理员创建新空间，When 查询开放规则，Then 返回 7 条默认规则（周一至周五 08:00–22:00，周六、周日 09:00–21:00）。

**关联 API**：`GET /api/v1/spaces/{id}/open-rules`、`PUT /api/v1/spaces/{id}/open-rules`

### REQ-D-007 授权维护与版本冲突

**来源**：D-R03

**规则**

- 维护空间、座位和开放规则需要 `d.catalog.manage` 权限。
- 本期 `room_admin` 使用全局范围，可维护全部空间，不按院系拆分管理员。
- 并发修改使用版本号或条件更新，避免旧数据覆盖新修改。
- 成功维护写入审计事件。
- 创建座位检查父空间存在。

**验收标准**

- Given `room_admin` 用户，When 修改任意空间或在任意空间创建座位，Then 允许。
- Given 无 `d.catalog.manage` 的用户，When 修改空间，Then 返回 403 `FORBIDDEN`。
- Given 管理员基于旧版本提交更新，When 另一管理员已修改，Then 返回 409 冲突。
- Given 成功更新，When 查询审计，Then 能定位操作者、对象和时间。

**关联 API**：`PATCH /api/v1/spaces/{id}`、`PATCH /api/v1/seats/{id}`

### REQ-D-008 基础启停与业务限制分离

**来源**：D-R04

**规则**

- `status` 表示行政启用或停用。
- 行政状态与 M1/M2/M3 的动态限制分离。
- D 不因维修验收或审批撤销自动启用资源。
- D 不自动取消预约或产生违约。

**验收标准**

- Given 空间被管理员停用，When 某维修工单验收，Then 空间仍为停用。
- Given 空间行政启用但有整室占用，When 查询基础资料，Then 返回启用状态，但不承诺可约。
- Given 维修验收，When 查询座位，Then D 的行政状态不变。

**关联 API**：`GET /api/v1/spaces/{id}`、`PATCH /api/v1/spaces/{id}`

## 关联决策

- 主数据启停由管理员维护，动态可约性由 M1 根据限制计算。
- 本期不按院系拆分教室管理员，`room_admin` 的授权记录使用 `global` 范围。
