---
module: INT
status: reviewed
source: openspec/changes/add-common-layer-foundation/specs/common-service-contracts/spec.md (D-C01..C05)
---

# 跨模块契约与写回

## 范围

公共层与业务模块的服务边界、依赖不可用处理、M2/M3 到 M1 的写回、来源追溯和可重建部署。

## 需求

### REQ-INT-001 一个公共服务和四个公开子域边界

**来源**：D-C01

**规则**

- D 作为一个服务部署，内部按 identity、catalog、notification、audit 四个子域拆分。
- 子域之间及业务模块对 D 的调用只能使用公开接口。
- 不得读取其他子域或模块数据库。
- 接口遵循共享的 ID、时间、错误和请求追踪约定。

**验收标准**

- Given 使用某子域凭据访问其他子域数据，When 调用，Then 拒绝。
- Given 未认证、无权限或版本冲突请求，When 调用，Then 按共享契约返回可追踪错误。
- Given 业务模块尝试直接连接 D 数据库，When 部署检查，Then 拒绝或告警。

**关联 API**：`spec/api/d/*/openapi.yaml`

### REQ-INT-002 依赖不可用不降级为放行

**来源**：D-C02

**规则**

- 无法完成身份或必要主数据校验时返回 503。
- 不得把依赖错误当作授权通过或资源开放。
- 已受理的异步通知和审计任务保持可恢复。

**验收标准**

- Given D 身份服务不可用，When 业务模块收到写请求，Then 返回 503，不写入。
- Given 前端声明管理员身份，When 服务无法验证，Then 拒绝，不采信声明。
- Given 通知或审计暂时失败，When 服务恢复，Then 任务继续处理。

**关联 API**：各服务内部认证与写回接口

### REQ-INT-003 两条真实状态写回链路

**来源**：D-C03

**规则**

- M2 最终批准写入 `M2_ROOM` 空间限制，覆盖申请时段。
- M3 开始维修写入 `M3_REPAIR` 空间限制，验收后释放。
- 限制按来源模块和业务编号定位。
- 解除一条限制不得清除其他限制。
- D 主数据启用状态不被写回覆盖。

**验收标准**

- Given M2 批准 14:00–16:00，When M1 查询该时段，Then 拒绝个人预约。
- Given M2 撤销，When 释放，Then 只释放 `M2_ROOM` 来源。
- Given 同空间两张维修工单，When 第一张验收，Then 座位仍不可约；第二张验收后才恢复。
- Given M2 占用与 M3 维修同时存在，When M2 撤销，Then 维修限制仍生效。

**关联 API**：`POST /internal/v1/restrictions`、`DELETE /internal/v1/restrictions/{source}/{source_ref}`

### REQ-INT-004 来源追溯和过期请求保护

**来源**：D-C04

**规则**

- M1、M2、M3 的状态写入保留来源标识。
- 已解除限制的过期登记请求不得重新激活限制。
- 服务身份只能操作自身来源。
- 验收查询 M1 业务事实和关联审计，不只看调用返回成功。

**验收标准**

- Given 限制已解除，When 旧登记请求延迟到达，Then 不重新激活。
- Given 查询同时受 M2 和 M3 影响的座位，When 请求状态，Then 返回两个来源及业务编号。
- Given 审计查询，When 追踪某次写回，Then 能关联来源服务与操作时间。

**关联 API**：`GET /internal/v1/seats/{seat_id}/state`、`POST /internal/v1/audit/events`

### REQ-INT-005 可重建和可追踪的部署

**来源**：D-C05

**规则**

- 通过版本化迁移和幂等种子从空库启动。
- 重复执行种子不产生重复实体，不覆盖已维护数据或重置密码。
- 部署暴露版本和就绪状态。
- 迁移或测试失败阻止后续部署。

**验收标准**

- Given 空库，When 执行全部迁移并连续执行两次种子，Then 服务可启动且无重复数据。
- Given 已有账号，When 再次执行种子，Then 密码不被重置。
- Given 迁移失败，When 流水线执行，Then 不进入部署阶段。
- Given 已部署版本，When 查询 `/health`，Then 返回版本和就绪状态。

**关联 API**：`GET /health`、`GET /version`
