# D 空间与座位主数据库结构（campus_d.catalog）

- 状态：待小组评审
- 维护组：M1 组（ADR-0002）
- 迁移目录：`migrations/versions/d/`
- 相关迁移：`0001_initial`

## 表清单

| 表 | 用途 |
|---|---|
| `spaces` | 自习室/空间 |
| `seats` | 座位 |
| `space_open_rules` | 周期开放规则 |
| `space_open_exceptions` | 特殊日期开放/关闭 |

## spaces

| 字段 | 类型 | 空 | 说明 |
|---|---|---|---|
| `id` | BIGINT | 否 | 主键，自增 |
| `code` | VARCHAR(64) | 否 | 空间编号 |
| `name` | VARCHAR(128) | 否 | 空间名称 |
| `department_id` | BIGINT | 是 | 院系自习室所属院系；公共空间为空 |
| `category` | VARCHAR(16) | 否 | `public` 或 `department` |
| `status` | VARCHAR(16) | 否 | 应用默认 `ENABLED` |
| `version` | INTEGER | 否 | 乐观锁版本，应用默认 1 |
| `created_at` | DATETIME | 否 | 应用默认 UTC 当前时间 |
| `updated_at` | DATETIME | 否 | 应用默认 UTC 当前时间 |

**外键**：`department_id -> departments.id`。

**唯一约束**：`(code)`。

**说明**

- `category=department` 时必须指定 `department_id`（应用层校验）。
- `status` 只表示行政启用/停用，不代表当前是否可预约；可约性由 M1 根据限制计算。
- 更新时校验 `version`，旧版本提交返回 409。

## seats

| 字段 | 类型 | 空 | 说明 |
|---|---|---|---|
| `id` | BIGINT | 否 | 主键，自增 |
| `space_id` | BIGINT | 否 | 关联 `spaces.id` |
| `code` | VARCHAR(64) | 否 | 座位编号 |
| `socket_types` | JSON | 否 | 插座类型数组，元素为 `fixed` / `rail`；空数组表示普通座位 |
| `status` | VARCHAR(16) | 否 | 应用默认 `ENABLED` |
| `version` | INTEGER | 否 | 乐观锁版本，应用默认 1 |
| `created_at` | DATETIME | 否 | 应用默认 UTC 当前时间 |
| `updated_at` | DATETIME | 否 | 应用默认 UTC 当前时间 |

**外键**：`space_id -> spaces.id`。

**唯一约束**：`(space_id, code)`。

**说明**

- 一个座位可以同时有固定插座和移动导轨插座。
- 没有物理删除接口；停用通过 `status=DISABLED`。

## space_open_rules

| 字段 | 类型 | 空 | 说明 |
|---|---|---|---|
| `id` | BIGINT | 否 | 主键，自增 |
| `space_id` | BIGINT | 否 | 关联 `spaces.id` |
| `weekday` | INTEGER | 否 | 星期，1–7 |
| `open_time` | VARCHAR(5) | 否 | 开放时间，`HH:MM` |
| `close_time` | VARCHAR(5) | 否 | 关闭时间，`HH:MM` |
| `valid_from` | DATE | 是 | 规则生效日期 |
| `valid_to` | DATE | 是 | 规则失效日期 |

**外键**：`space_id -> spaces.id`。

**说明**

- 同一空间可以有多条星期规则。
- 没有有效规则时视为不开放。
- 当前表没有 timezone 列；业务时区统一为 `Asia/Shanghai`。
- 当前 `open_time` 必须早于 `close_time`，不支持跨日窗口（如 22:00–02:00）。

## space_open_exceptions

| 字段 | 类型 | 空 | 说明 |
|---|---|---|---|
| `id` | BIGINT | 否 | 主键，自增 |
| `space_id` | BIGINT | 否 | 关联 `spaces.id` |
| `date` | DATE | 否 | 例外日期 |
| `is_closed` | BOOLEAN | 否 | 是否全天关闭，应用默认 false |
| `open_time` | VARCHAR(5) | 是 | 例外开放时间；关闭时为空 |
| `close_time` | VARCHAR(5) | 是 | 例外关闭时间；关闭时为空 |

**外键**：`space_id -> spaces.id`。

**唯一约束**：`(space_id, date)`。

**说明**：日期例外优先于周期规则；`is_closed=true` 时全天不开放。

## 变更记录

| 日期 | 变更 | 依据 | 评审 |
|---|---|---|---|
| 2026-11-04 | 首次按当前模型和迁移整理 | `migrations/versions/d/0001_initial.py`、`app/catalog/models.py` | 待小组评审 |
