# API 契约

本目录保存已冻结的接口契约。草案先放 `docs/<模块>/` 或 OpenSpec 变更中。

## 结构

| 路径 | 内容 |
|---|---|
| `common/conventions.md` | 路径、认证、错误、分页、幂等、数据约定 |
| `m1/openapi.yaml` | 自习座位预约 |
| `m2/openapi.yaml` | 整教室预约与审批 |
| `m3/openapi.yaml` | 物业报修 |
| `d/identity/openapi.yaml` | 身份与权限 |
| `d/catalog/openapi.yaml` | 空间与座位主数据 |
| `d/notification/openapi.yaml` | 通知 |
| `d/audit/openapi.yaml` | 审计 |
| `events/restrictions.md` | M2/M3 到 M1 的写回契约 |

## 状态

当前为 `reviewed`：契约已写完，等待相关模块组确认后改为 `approved`。
冻结后，实现与测试都以本目录为准，不以某个服务的代码为事实来源。

## 校验

```bash
# 任选一种
npx @redocly/cli lint spec/api/m1/openapi.yaml
python -m openapi_spec_validator spec/api/m1/openapi.yaml
```
