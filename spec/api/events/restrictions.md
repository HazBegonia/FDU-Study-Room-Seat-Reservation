# 座位限制写回契约

状态：`reviewed`。

M2 和 M3 通过 M1 的内部接口写入和释放空间限制。M1 保存来源事实，D 审计记录操作证据。

## 写入

```http
POST /internal/v1/restrictions
X-Service-Token: <m2-or-m3-token>
Idempotency-Key: <source>-<source_ref>-<action>
Content-Type: application/json
```

```json
{
  "source": "M2_ROOM",
  "source_ref": "123",
  "scope_type": "space",
  "scope_id": 12,
  "start_at": "2026-11-02T06:00:00Z",
  "end_at": "2026-11-02T09:00:00Z"
}
```

| 字段 | 类型 | 说明 |
|---|---|---|
| `source` | string | `M2_ROOM` 或 `M3_REPAIR` |
| `source_ref` | string | 申请 ID 或工单 ID |
| `scope_type` | string | `space` 或 `seat` |
| `scope_id` | integer | 空间或座位 ID |
| `start_at` | string/null | UTC；维修下架可为 null |
| `end_at` | string/null | UTC；长期限制可为 null |

成功返回 `201`：

```json
{
  "id": 7001,
  "source": "M2_ROOM",
  "source_ref": "123",
  "scope_type": "space",
  "scope_id": 12,
  "status": "ACTIVE"
}
```

## 释放

```http
DELETE /internal/v1/restrictions/{source}/{source_ref}
X-Service-Token: <m2-or-m3-token>
```

- 只释放该来源与该业务编号对应的限制。
- 不存在时返回 `204`，视为幂等成功。
- 不影响其他来源的限制。

## 幂等

- 同一 `source + source_ref + action` 重复提交返回首次结果。
- 同一幂等键不同请求体返回 `409 IDEMPOTENCY_CONFLICT`。
- 释放操作天然幂等。

## 多来源语义

```
座位可约 = 空间启用
         and 座位启用
         and 开放规则覆盖
         and 没有任何生效限制

限制来源：
  M1_BOOKING  座位级，预约时段
  M2_ROOM     空间级，审批时段
  M3_REPAIR   空间级，开始维修到验收
```

解除一张维修工单只移除它自己的限制。只有所有限制都解除，座位才恢复可约。

## 失败处理

- M1 返回 `503` 时，调用方不得标记业务成功，保留待重试状态。
- 过期登记请求不得重新激活已释放的限制。
- 服务令牌只能操作自身来源，来源字段不能替代服务身份。
