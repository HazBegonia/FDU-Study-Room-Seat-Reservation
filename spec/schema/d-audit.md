# D 审计数据库结构（campus_d.audit）

- 状态：待小组评审
- 维护组：M2 组（ADR-0002）
- 迁移目录：`migrations/versions/d/`
- 相关迁移：`0003_audit`

## 表清单

| 表 | 用途 |
|---|---|
| `audit_events` | 关键操作审计事件 |

## audit_events

| 字段 | 类型 | 空 | 说明 |
|---|---|---|---|
| `id` | BIGINT | 否 | 主键，自增 |
| `event_id` | VARCHAR(128) | 否 | 来源事件 ID，用于去重 |
| `source` | VARCHAR(32) | 否 | 来源，如 `d`、`m1`、`m2`、`m3` |
| `actor_type` | VARCHAR(16) | 否 | `USER`、`SERVICE`、`SYSTEM`、`PUBLIC` |
| `actor_id` | VARCHAR(64) | 否 | 操作者 ID；系统任务为任务标识 |
| `action` | VARCHAR(64) | 否 | 动作，如 `m1.booking.create` |
| `object_type` | VARCHAR(48) | 否 | 对象类型，如 `booking`、`repair_order` |
| `object_id` | VARCHAR(64) | 否 | 对象 ID |
| `result` | VARCHAR(16) | 否 | 操作结果：`SUCCESS`、`FAILURE` |
| `change_summary` | JSON | 否 | 变更摘要，应用默认空对象 |
| `request_id` | VARCHAR(64) | 否 | 请求追踪 ID，应用默认空字符串 |
| `occurred_at` | DATETIME | 否 | 业务发生时间 |
| `received_at` | DATETIME | 否 | D 接收时间，应用默认 UTC 当前时间 |

**唯一约束**：`(source, event_id)`。

**说明**

- 同一来源同一 `event_id` 的相同内容返回原记录；内容不同返回 409。
- `change_summary` 不允许包含密码、令牌、密钥等敏感字段；应用层会在写入前拒绝。
- 当前没有修改或删除审计事件的接口。
- 审计日志不是 M1 座位占用状态的替代数据源；当前座位状态仍以 M1 `seat_restrictions` 为准。

## 变更记录

| 日期 | 变更 | 依据 | 评审 |
|---|---|---|---|
| 2026-11-04 | 首次按当前模型和迁移整理 | `migrations/versions/d/0003_audit.py`、`app/audit/models.py` | 待小组评审 |
