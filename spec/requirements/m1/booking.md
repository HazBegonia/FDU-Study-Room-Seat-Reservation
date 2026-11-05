---
module: M1
status: reviewed
source: docs/m1/需求草案.md
---

# M1 自习座位预约

## 范围

学生搜索自习室和座位、预约时段、签到、违约记录与历史复用；教室管理员维护座位状态，运营管理员只读查看统计。

## 角色

- 学生：搜索、预约、签到、查看历史。
- 教室管理员（`room_admin`）：维护座位与开放时间、查看签到码和统计。
- 运营管理员（`operations_admin`）：只读查看预约与统计。
- 超级系统管理员（`super_admin`）：系统配置与全量查询。

## 需求

### REQ-M1-001 按条件搜索座位

**规则**

- 可按院系、开放时间、插座类型筛选。
- 普通座位（没有任何插座标记）作为一个独立筛选条件。
- 只返回基础状态启用、且目标时段没有生效限制的座位。
- 分页返回，默认每页 20 条，最大 100 条。

**验收标准**

- Given 座位属于院系 X，When 院系 Y 的学生筛选院系 X，Then 不返回该座位。
- Given 座位在目标时段存在 `M3_REPAIR` 限制，When 学生搜索该时段，Then 该座位不出现在结果中。
- Given 座位只有移动导轨插座，When 学生筛选固定插座，Then 不返回该座位。
- Given 座位没有任何插座标记，When 学生筛选普通座位，Then 返回该座位。

**关联 API**：`GET /api/v1/spaces`、`GET /api/v1/spaces/{space_id}/seats`

### REQ-M1-002 预约时段与时长

**规则**

- 预约以整点小时为单位，区间左闭右开 `[start_at, end_at)`。
- 单次最长 `max_booking_hours` 小时，默认 4，可通过系统参数调整。
- 开始时间不得早于当前时间。

**验收标准**

- Given 学生提交 14:00–18:00，When 上限为 4 小时，Then 创建成功。
- Given 学生提交 14:00–19:00，When 上限为 4 小时，Then 返回 422 `DURATION_EXCEEDED`。
- Given 学生提交 14:30 开始，When 提交，Then 返回 422 `INVALID_TIME_RANGE`。

**关联 API**：`POST /api/v1/bookings`

### REQ-M1-003 院系限制

**规则**

- 院系自习室只允许本院系学生预约。
- 公共自习室不限制院系。
- 院系与归属以 D 返回的可信属性为准，不采信请求体。

**验收标准**

- Given 学生属于院系 A，When 预约院系 B 的自习室，Then 返回 403 `FORBIDDEN`。
- Given 学生属于院系 A，When 预约公共自习室，Then 允许预约。

**关联 API**：`POST /api/v1/bookings`

### REQ-M1-004 签到

**规则**

- 每个自习室每天有一个动态签到码。
- 学生只能在预约开始后 15 分钟内签到。
- 签到码由管理员或教室屏幕获取。

**验收标准**

- Given 预约 14:00 开始，When 学生在 14:10 提交正确签到码，Then 状态变为 `CHECKED_IN`。
- Given 预约 14:00 开始，When 学生在 14:16 签到，Then 返回 409 `CHECKIN_EXPIRED`。
- Given 签到码属于其他自习室，When 学生提交，Then 返回 422 `INVALID_CHECKIN_CODE`。

**关联 API**：`POST /api/v1/bookings/{booking_id}/check-in`、`GET /api/v1/spaces/{space_id}/checkin-code`

### REQ-M1-005 提醒

**规则**

- 预约开始前 15 分钟发送提醒。
- 预约开始后 10 分钟仍未签到，再次提醒。

**验收标准**

- Given 预约 14:00 开始，When 到达 13:45，Then 产生一条提醒通知。
- Given 14:00 预约未签到，When 到达 14:10，Then 产生第二条提醒通知。

**关联 API**：内部调用 D 通知服务

### REQ-M1-006 违约

**规则**

- 预约开始后 15 分钟仍未签到，自动取消预约并释放座位。
- 记录一次违约，记录包含用户、预约、原因和时间。

**验收标准**

- Given 14:00 预约未签到，When 到达 14:15，Then 预约状态为 `NO_SHOW`，座位释放，违约记录 +1。
- Given 同一预约已被超时处理，When 定时任务再次执行，Then 不重复记录违约。

**关联 API**：内部定时任务

### REQ-M1-007 历史复用

**规则**

- 学生可查看本人的历史预约。
- 可对历史记录中的座位再次发起预约。

**验收标准**

- Given 学生有已完成的预约，When 查询历史，Then 返回该预约。
- Given 学生选择历史座位，When 目标时段可约，Then 创建新预约而不是修改历史记录。

**关联 API**：`GET /api/v1/bookings/me`、`POST /api/v1/bookings`

### REQ-M1-008 运营统计

**规则**

- 管理员可查看自习室和座位的预约数量、使用率与违约次数。
- 使用率 = 统计区间内已预约座位小时数 ÷（启用座位数 × 区间开放小时数），取值 0–1；空间统计按空间容量计算，座位统计按单个座位开放小时计算。
- 统计按时间范围过滤，与区间有重叠的预约计入。

**验收标准**

- Given 管理员选择本周，When 查询统计，Then 返回各自习室的预约数和违约数。
- Given 普通学生请求统计，When 调用接口，Then 返回 403。

**关联 API**：`GET /api/v1/admin/stats`

### REQ-M1-009 座位状态来源

**规则**

- 座位状态必须记录写入来源：`M1_BOOKING`、`M2_ROOM`、`M3_REPAIR`。
- 每条限制包含来源业务编号 `source_ref`。
- 解除限制只按 `source + source_ref` 释放，不影响其他来源。

**验收标准**

- Given 同一座位同时有预约和维修限制，When 查询状态，Then 返回两个来源。
- Given 维修限制解除，When 查询座位，Then 预约限制仍然有效。

**关联 API**：`GET /internal/v1/seats/{seat_id}/state`、`POST /internal/v1/restrictions`、`DELETE /internal/v1/restrictions/{source}/{source_ref}`

### REQ-M1-010 并发预约

**规则**

- 同一座位同一时段只允许一个有效预约。
- 并发请求只能有一个成功，其余返回 409。

**验收标准**

- Given 两个学生同时预约同一座位同一时段，When 两个请求并发到达，Then 一个成功，一个返回 409 `BOOKING_CONFLICT`。
- Given 数据库唯一约束冲突，When 捕获异常，Then 返回 409 而不是 500。

**关联 API**：`POST /api/v1/bookings`

## 不在范围内

- 候补队列
- 跨校区座位调度
- 微信小程序端

## 待确认

- 违约达到多少次后限制预约。
- 签到是否允许在预约开始前进行。
