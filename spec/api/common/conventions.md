# 共享 API 与数据约定

状态：`reviewed`。冻结后所有服务必须遵守。

## 路径与版本

- 对外接口：`/api/v1`
- 服务间接口：`/internal/v1`
- 健康检查：`/health`
- 版本：`/version`

## 请求与响应

- JSON，UTF-8，字段名 `snake_case`。
- 时间使用 ISO 8601 UTC，例如 `2026-10-30T08:00:00Z`。
- 每个请求可带 `X-Request-Id`，响应与日志回传同一值。
- 列表响应：

```json
{"items": [], "page": 1, "page_size": 20, "total": 0}
```

分页参数 `page`（从 1 开始）与 `page_size`（默认 20，最大 100）。

## 认证

| 场景 | 凭据 |
|---|---|
| 用户调用 | `Authorization: Bearer <session_token>` |
| 服务调用 | `X-Service-Token: <token>` |
| 服务代表用户 | 同时携带两者 |

- D 签发不透明会话令牌，服务端保存哈希和过期时间。
- 业务服务调用 `POST /internal/v1/auth/introspect` 校验用户令牌，返回用户 ID、院系、角色、权限和数据范围。
- 校验结果可缓存 30 秒；退出、停用或撤销后，缓存到期即失效。
- 服务令牌从环境变量读取，不写入仓库。

## 错误

```json
{
  "code": "BOOKING_CONFLICT",
  "message": "该时段已被占用",
  "request_id": "req-...",
  "details": {}
}
```

| HTTP | 用途 |
|---|---|
| 400 | 请求格式错误 |
| 401 | 未认证或会话失效 |
| 403 | 无权限或超出数据范围 |
| 404 | 资源不存在 |
| 409 | 并发冲突、幂等冲突、状态不允许 |
| 422 | 业务校验失败 |
| 503 | 依赖服务不可用 |

错误码使用大写下划线，按模块加前缀，例如 `BOOKING_CONFLICT`、`ORDER_INVALID_STATE`。

## 幂等

- 写回接口必须接受 `Idempotency-Key`。
- 同一 key 与同一请求体返回首次结果。
- 同一 key 不同请求体返回 409 `IDEMPOTENCY_CONFLICT`。
- 幂等记录至少保留 24 小时。

## 数据

- 一个 MySQL 实例，四个库：`campus_d`、`campus_m1`、`campus_m2`、`campus_m3`。
- 每个服务使用独立数据库账号，只授予本库权限。
- 表名、字段名 `snake_case`，表名用复数。
- 主键 `BIGINT UNSIGNED AUTO_INCREMENT`，对外以整数暴露，不复用。
- 时间字段 `DATETIME(6)`，存 UTC；业务时区为 `Asia/Shanghai`。
- 主数据不物理删除，用 `status` 表示启用、停用、注销。
- 迁移按服务放 `migrations/versions/<服务>/`，种子放 `migrations/seed/`，必须幂等。
- 结构变更只能通过 Alembic revision，禁止手工改库。

## 跨模块

- 只通过公开接口调用，不跨库读数据，不 import 对方内部实现。
- 写回请求携带 `source` 与 `source_ref`，接收方按二者去重。
- 依赖不可用时返回 503，不得降级放行。
