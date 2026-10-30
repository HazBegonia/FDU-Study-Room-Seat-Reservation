# M3 API 草案

状态：草案。冻结后导出为 `spec/api/m3/openapi.yaml`。

## 公开接口

| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| POST | `/api/v1/orders` | `m3.order.create` | 上报故障 |
| GET | `/api/v1/orders/me` | `m3.order.read_self` | 本人上报的工单 |
| GET | `/api/v1/orders/{id}` | 本人、维修人员或管理员 | 工单详情 |
| GET | `/api/v1/orders` | `m3.order.read_all` | 全部工单，支持状态筛选 |
| POST | `/api/v1/orders/{id}/assign` | `m3.order.assign` | 派单 |
| POST | `/api/v1/orders/{id}/start` | `m3.order.process` | 开始维修 |
| POST | `/api/v1/orders/{id}/complete` | `m3.order.process` | 提交完工 |
| POST | `/api/v1/orders/{id}/accept` | 上报人（`m3.order.accept_self`）或 `m3.order.accept_all` | 验收 |
| POST | `/api/v1/orders/{id}/rate` | 上报人 | 评价 |
| POST | `/api/v1/orders/{id}/cancel` | 上报人或管理员 | 取消 |

### 上报

```http
POST /api/v1/orders
Authorization: Bearer <token>

{
  "space_id": 12,
  "seat_id": 101,
  "description": "插座无法通电",
  "priority": "NORMAL"
}
```

```json
{
  "id": 501,
  "status": "REPORTED",
  "space_id": 12,
  "seat_id": 101,
  "created_at": "2026-11-02T02:00:00Z"
}
```

### 开始维修

```http
POST /api/v1/orders/501/start
{}
```

成功后返回 `status = IN_PROGRESS`，并已在 M1 写入 `M3_REPAIR` 来源限制。

### 验收

```http
POST /api/v1/orders/501/accept
{"comment": "已修复"}
```

成功后返回 `status = ACCEPTED`，对应限制已释放。

### 评价

```http
POST /api/v1/orders/501/rate
{"score": 5, "comment": "处理及时"}
```

## 错误码

| 错误码 | HTTP | 场景 |
|---|---|---|
| `ORDER_NOT_FOUND` | 404 | 工单不存在 |
| `FORBIDDEN` | 403 | 无权操作该工单 |
| `INVALID_STATE` | 409 | 当前状态不允许该操作 |
| `ALREADY_RATED` | 409 | 重复评价 |
| `ALREADY_ASSIGNED` | 409 | 工单已派单 |
| `DEPENDENCY_UNAVAILABLE` | 503 | M1 或 D 不可用 |
