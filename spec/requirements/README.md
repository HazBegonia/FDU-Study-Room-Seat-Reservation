# 需求基线

本目录保存已评审的需求。草案先放 `docs/<模块>/`，评审通过后移入这里。

## 编号

| 前缀 | 范围 |
|---|---|
| `REQ-M1-*` | 自习座位预约 |
| `REQ-M2-*` | 整教室预约与审批 |
| `REQ-M3-*` | 物业报修工单 |
| `REQ-D-*` | 公共层身份、主数据、通知、审计 |
| `REQ-INT-*` | 跨模块契约与写回链路 |

编号一经使用不再复用。删除的需求保留编号并标记 `deprecated`。

## 状态

`draft` → `reviewed` → `approved` → `implemented` → `verified`

缺少验收标准的需求不视为完整需求，不得标为 `approved`。

## 索引

| 文件 | 需求 |
|---|---|
| `m1/booking.md` | REQ-M1-001 ~ REQ-M1-010 |
| `m2/application.md` | REQ-M2-001 ~ REQ-M2-009 |
| `m3/order.md` | REQ-M3-001 ~ REQ-M3-010 |
| `d/identity.md` | REQ-D-001 ~ REQ-D-004、REQ-D-017 |
| `d/catalog.md` | REQ-D-005 ~ REQ-D-008 |
| `d/notification.md` | REQ-D-009 ~ REQ-D-012 |
| `d/audit.md` | REQ-D-013 ~ REQ-D-016 |
| `integration/write-back.md` | REQ-INT-001 ~ REQ-INT-005 |

## 追踪

每条需求在文末列出关联 API。完整的实现位置、测试位置和状态见：

- [traceability.md](traceability.md)：51 条需求的追踪矩阵；
- [known-gaps.md](known-gaps.md)：未完成和部分实现的明确记录。

需求状态变化时，两份文件要同步更新。
