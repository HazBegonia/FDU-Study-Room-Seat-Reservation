# D 通知数据库结构（campus_d.notification）

- 状态：待小组评审
- 维护组：M3 组（ADR-0002）
- 迁移目录：`migrations/versions/d/`
- 相关迁移：`0002_notifications`

## 表清单

| 表 | 用途 |
|---|---|
| `notifications` | 通知受理记录与投递状态 |
| `notification_attempts` | 每次投递尝试的结果 |

## notifications

| 字段 | 类型 | 空 | 说明 |
|---|---|---|---|
| `id` | BIGINT | 否 | 主键，自增 |
| `event_id` | VARCHAR(128) | 否 | 来源事件 ID，用于去重 |
| `source` | VARCHAR(32) | 否 | 来源服务，如 `m1`、`m2`、`m3` |
| `recipient_id` | BIGINT | 否 | 收件人 D `users.id` |
| `recipient_address` | VARCHAR(255) | 是 | 可选投递地址；为空时使用默认地址 |
| `type` | VARCHAR(48) | 否 | 通知类型，如 `BOOKING_REMINDER` |
| `object_type` | VARCHAR(48) | 是 | 业务对象类型，如 `booking` |
| `object_id` | VARCHAR(64) | 是 | 业务对象 ID |
| `content` | JSON | 否 | 标题、正文等内容，应用默认空对象 |
| `status` | VARCHAR(16) | 否 | 应用默认 `PENDING` |
| `attempts` | INTEGER | 否 | 已尝试次数，应用默认 0 |
| `last_error` | VARCHAR(255) | 是 | 最近一次失败原因 |
| `expires_at` | DATETIME | 是 | 失效时间；过期后不再投递 |
| `created_at` | DATETIME | 否 | 应用默认 UTC 当前时间 |
| `updated_at` | DATETIME | 否 | 应用默认 UTC 当前时间 |

**唯一约束**：`(source, event_id)`。

**状态取值**：`PENDING`、`RETRYING`、`ACCEPTED`、`FAILED`、`EXPIRED`。

**说明**

- 同一来源同一 `event_id` 的相同内容返回原记录；内容不同返回 409。
- `PENDING` 表示已受理，不代表已送达；投递成功后才变为 `ACCEPTED`。
- 暂时失败进入 `RETRYING`，达到最大尝试次数后变为 `FAILED`。
- 过期通知不再投递。

## notification_attempts

| 字段 | 类型 | 空 | 说明 |
|---|---|---|---|
| `id` | BIGINT | 否 | 主键，自增 |
| `notification_id` | BIGINT | 否 | 关联 `notifications.id` |
| `attempt_no` | INTEGER | 否 | 第几次尝试 |
| `channel` | VARCHAR(16) | 否 | 通道，如 `console`、`email` |
| `status` | VARCHAR(16) | 否 | 该次尝试结果 |
| `error` | VARCHAR(255) | 是 | 失败原因 |
| `created_at` | DATETIME | 否 | 应用默认 UTC 当前时间 |

**外键**：`notification_id -> notifications.id`。

**说明**：每次投递都会追加一条尝试记录，便于排查重试和失败原因。

## 变更记录

| 日期 | 变更 | 依据 | 评审 |
|---|---|---|---|
| 2026-11-04 | 首次按当前模型和迁移整理 | `migrations/versions/d/0002_notifications.py`、`app/notification/models.py` | 待小组评审 |
