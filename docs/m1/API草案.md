# M1 API 草案

状态：草案。冻结后导出为 `spec/api/m1/openapi.yaml`。
通用约定见 `docs/common/共享约定.md`。

## 公开接口

| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/api/v1/spaces` | 登录 | 查询自习室，支持院系、插座筛选 |
| GET | `/api/v1/spaces/{space_id}/seats` | 登录 | 查询时段内可预约座位 |
| POST | `/api/v1/bookings` | `m1.booking.create` | 创建预约 |
| GET | `/api/v1/bookings/me` | `m1.booking.read_self` | 本人预约 |
| GET | `/api/v1/bookings/{booking_id}` | 本人或 `m1.booking.read_all` | 预约详情 |
| POST | `/api/v1/bookings/{booking_id}/check-in` | 本人 | 签到 |
| POST | `/api/v1/bookings/{booking_id}/cancel` | 本人 | 取消预约 |
| GET | `/api/v1/spaces/{space_id}/checkin-code` | `m1.checkin.scan` | 当日签到码 |
| GET | `/api/v1/admin/stats` | `m1.stats.read` | 空间预约统计 |
| GET | `/api/v1/admin/seat-stats` | `m1.stats.read` | 座位预约统计 |

### 创建预约

```http
POST /api/v1/bookings
Authorization: Bearer <token>
Content-Type: application/json

{
  "seat_id": 101,
  "start_at": "2026-11-02T06:00:00Z",
  "end_at": "2026-11-02T08:00:00Z"
}
```

```json
{
  "id": 9001,
  "seat_id": 101,
  "space_id": 12,
  "start_at": "2026-11-02T06:00:00Z",
  "end_at": "2026-11-02T08:00:00Z",
  "status": "PENDING_CHECKIN"
}
```

### 签到

```http
POST /api/v1/bookings/9001/check-in
{"code": "834271"}
```

## 内部接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/internal/v1/seats/{seat_id}/state` | 座位当前状态与来源 |
| GET | `/internal/v1/spaces/{space_id}/availability` | 时段内是否可被整室占用 |
| POST | `/internal/v1/restrictions` | 写入 M2/M3 限制 |
| DELETE | `/internal/v1/restrictions/{source}/{source_ref}` | 按来源释放限制 |

### 写入限制

```http
POST /internal/v1/restrictions
X-Service-Token: <m2-or-m3-token>
Idempotency-Key: m2-123-approve
Content-Type: application/json

{
  "source": "M2_ROOM",
  "source_ref": "123",
  "scope_type": "space",
  "scope_id": 12,
  "start_at": "2026-11-02T06:00:00Z",
  "end_at": "2026-11-02T09:00:00Z"
}
```

## 错误码

| 错误码 | HTTP | 场景 |
|---|---|---|
| `AUTH_REQUIRED` | 401 | 未登录或会话失效 |
| `FORBIDDEN` | 403 | 无权限或院系不符 |
| `SEAT_NOT_FOUND` | 404 | 座位不存在 |
| `BOOKING_CONFLICT` | 409 | 时段已被占用 |
| `INVALID_TIME_RANGE` | 422 | 非整点、时长超限或结束早于开始 |
| `SPACE_CLOSED` | 422 | 时段不在开放规则内 |
| `CHECKIN_EXPIRED` | 409 | 超出签到窗口 |
| `DEPENDENCY_UNAVAILABLE` | 503 | D 服务不可用 |
