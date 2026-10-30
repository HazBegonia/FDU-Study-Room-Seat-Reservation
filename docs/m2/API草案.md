# M2 API 草案

状态：草案。冻结后导出为 `spec/api/m2/openapi.yaml`。

## 公开接口

| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| POST | `/api/v1/applications` | `m2.application.create` | 提交整教室申请 |
| GET | `/api/v1/applications/me` | 登录 | 本人申请列表 |
| GET | `/api/v1/applications/{id}` | 本人或审批人 | 申请详情与审批进度 |
| POST | `/api/v1/applications/{id}/cancel` | 本人 | 撤销申请 |
| GET | `/api/v1/applications/pending` | `m2.application.approve` | 待本人审批的申请 |
| POST | `/api/v1/applications/{id}/approve` | `m2.application.approve` | 批准当前层级 |
| POST | `/api/v1/applications/{id}/reject` | `m2.application.approve` | 驳回当前层级 |

### 提交申请

```http
POST /api/v1/applications
Authorization: Bearer <token>

{
  "space_id": 12,
  "start_at": "2026-11-05T01:00:00Z",
  "end_at": "2026-11-05T04:00:00Z",
  "purpose": "小组讨论",
  "expected_people": 30
}
```

```json
{
  "id": 123,
  "status": "PENDING",
  "current_step": 1,
  "steps": [
    {"step_no": 1, "approver_role": "room_admin", "decision": "PENDING"}
  ]
}
```

### 审批

```http
POST /api/v1/applications/123/approve
{"comment": "同意"}
```

```http
POST /api/v1/applications/123/reject
{"comment": "时段冲突"}
```

## 状态与错误

| 错误码 | HTTP | 场景 |
|---|---|---|
| `APPLICATION_NOT_FOUND` | 404 | 申请不存在 |
| `NOT_APPLICANT` | 403 | 非申请人撤销 |
| `NOT_CURRENT_APPROVER` | 403 | 非当前审批人 |
| `SELF_APPROVAL_FORBIDDEN` | 403 | 审批自己提交的申请 |
| `INVALID_STATE` | 409 | 当前状态不允许该操作 |
| `TIME_RANGE_INVALID` | 422 | 非整点、过去时间或结束早于开始 |
| `SPACE_UNAVAILABLE` | 409 | 空间已停用或时段被占用 |
| `DEPENDENCY_UNAVAILABLE` | 503 | M1 或 D 不可用 |

## 审批结果

批准或驳回后返回完整申请，包含 `status`、`current_step` 和 `steps`。
最终批准后 `status = APPROVED`，同时写入 M1 占用；写回失败时保持 `PENDING` 并返回 503。
