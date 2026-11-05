# 数据库结构基线

- 状态：待小组评审
- 整理日期：2026-11-04
- 依据：`migrations/versions/` 中的 Alembic 迁移与 `services/*/app/**/models.py`

本文档是数据库结构的正式说明入口。表结构以版本化迁移脚本和当前模型为准；本文档用于让组员、评审和后续接手者快速理解每个库有哪些表、字段和约束。

## 文档索引

| 文档 | 服务/子域 | 数据库 | 迁移目录 | 维护组（ADR-0002） |
|---|---|---|---|---|
| `m1.md` | M1 自习座位预约 | `campus_m1` | `migrations/versions/m1/` | M1 组 |
| `m2.md` | M2 整教室预约与审批 | `campus_m2` | `migrations/versions/m2/` | M2 组 |
| `m3.md` | M3 物业报修 | `campus_m3` | `migrations/versions/m3/` | M3 组 |
| `d-identity.md` | D 身份与权限 | `campus_d` | `migrations/versions/d/` | M2 组 |
| `d-catalog.md` | D 空间与座位主数据 | `campus_d` | `migrations/versions/d/` | M1 组 |
| `d-notification.md` | D 通知 | `campus_d` | `migrations/versions/d/` | M3 组 |
| `d-audit.md` | D 审计 | `campus_d` | `migrations/versions/d/` | M2 组 |

各组按模块分工维护，具体成员和评审记录登记在各文档的“变更记录”中。

## 数据库边界

- 一个 MySQL 实例，四个数据库：`campus_d`、`campus_m1`、`campus_m2`、`campus_m3`。
- 每个服务使用独立数据库账号，只授予本库权限。
- 服务之间不建跨库外键，只保存逻辑引用 ID，通过 HTTP 公开接口校验。
- D 内部按 identity、catalog、notification、audit 四个子域划分表的所有权；子域之间不直接读写对方的表。

## 通用约定

- 表名、字段名使用 `snake_case`，表名使用复数。
- 主键统一为 `BIGINT` 自增（模型层对 SQLite 使用 `INTEGER` 变体，便于测试）。
- 时间字段存 UTC，业务时区固定为 `Asia/Shanghai`。
- 主数据不物理删除，用 `status` 表示启用/停用。
- 状态字段使用大写字符串枚举，具体取值见各模块文档。
- 除唯一约束和外键自动索引外，当前未额外建立普通索引。
- 结构变更只能通过 `migrations/versions/` 中的 Alembic 脚本，禁止手工改库。

## 跨库逻辑引用

以下字段只保存对方服务的业务 ID，不建立数据库外键：

| 字段 | 所属服务 | 指向 |
|---|---|---|
| `bookings.user_id` | M1 | D `users.id` |
| `bookings.seat_id` / `space_id` | M1 | D `seats.id` / `spaces.id` |
| `room_applications.applicant_id` | M2 | D `users.id` |
| `room_applications.space_id` | M2 | D `spaces.id` |
| `repair_orders.reporter_id` / `assignee_id` | M3 | D `users.id` |
| `repair_orders.space_id` / `seat_id` | M3 | D `spaces.id` / `seats.id` |

跨库引用失效时，由调用方通过 D 的公开接口返回 404/403，不依赖数据库外键。

## 变更流程

1. 修改模型或新增表时，同时新增 Alembic 迁移，并更新对应结构文档。
2. 结构变更、跨模块字段变更需要受影响模块组共同确认。
3. 在空库上执行全部迁移和种子，确认可重放。
4. 运行受影响服务的测试和跨模块集成测试。
5. 在本文档对应模块的“变更记录”中登记日期、变更内容、评审人。

## 与早期草案的差异

以下差异是当前实现与 `docs/*/架构草案.md` 或 `docs/common/共享约定.md` 不完全一致的地方，本文档按代码实际情况记录：

| 项目 | 早期文档 | 当前实现 |
|---|---|---|
| D 会话表名 | `sessions` | `user_sessions` |
| M1 并发控制 | 文档只提“唯一约束或 SELECT FOR UPDATE” | 额外增加 `seat_mutexes` 表做座位级互斥 |
| M1 预约表 | 未列取消/提醒字段 | 增加 `cancelled_at`、`reminded_before_at`、`reminded_after_at` |
| 时间类型 | 约定 `DATETIME(6)` | 迁移和模型使用 `DATETIME`，未声明小数秒 |
| 主键类型 | 约定 `BIGINT UNSIGNED` | 实际为 `BIGINT`（有符号） |
| D 开放规则时区 | 文档要求包含业务时区 | 当前没有 timezone 列，统一使用 `Asia/Shanghai` |
| 跨日开放规则 | 文档提到跨日边界 | 当前 `replace_open_rules` 拒绝 `open_time >= close_time`，不支持跨日窗口 |
| 教室管理员范围 | 早期草案写“被分配的空间或院系” | 按 ADR-0004 使用全局范围，范围字段保留但本期不限制 |

## 文档维护约定

- 本文档只描述当前已落库的结构，不描述未来计划；计划放在 `spec/requirements/` 或 `openspec/changes/`。
- 字段说明优先写业务含义和状态取值，类型细节以迁移脚本为准。
- 如果代码与本文档冲突，先修代码或迁移，再同步本文档；不要让文档成为第二套实现。
