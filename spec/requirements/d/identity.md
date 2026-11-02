---
module: D
subdomain: identity
status: reviewed
source: openspec/changes/add-common-layer-foundation/specs/common-identity-access/spec.md (D-I01..I04)
---

# D 身份与权限

## 范围

本地账号认证、会话撤销、角色权限、数据范围、院系判断和服务身份。

## 需求

### REQ-D-001 本地登录与会话撤销

**来源**：D-I01

**规则**

- 支持预置本地账号登录、退出和获取本人身份。
- 登录成功签发不透明会话令牌，服务端保存哈希与过期时间。
- 无效密码、停用账号和不存在账号返回相同的认证失败响应。
- 退出、过期或停用后旧令牌失效。

**验收标准**

- Given 启用账号提交正确凭据，When 登录，Then 返回会话令牌和本人信息。
- Given 错误密码，When 登录，Then 返回 401，不泄露账号是否存在。
- Given 已退出的令牌，When 请求受保护接口，Then 返回 401。
- Given 账号被停用，When 使用旧令牌，Then 返回 401。

**关联 API**：`POST /api/v1/auth/login`、`POST /api/v1/auth/logout`、`GET /api/v1/auth/me`

### REQ-D-002 角色权限与资源范围

**来源**：D-I02

**规则**

- 支持创建角色、绑定权限点、向用户授予角色。
- 授权记录保留范围字段；本期 `room_admin` 使用全局范围，可管理全部空间，不按院系拆分管理员。
- 授权判断检查账号状态和权限点，默认拒绝未知权限。
- 不采信请求体中的用户 ID、角色或院系。
- 撤销授权后新请求立即生效。

**验收标准**

- Given `room_admin` 用户，When 修改任意空间，Then 允许。
- Given 无对应权限点的用户，When 管理空间，Then 返回 403 `FORBIDDEN`。
- Given 撤销用户权限，When 用户发起新请求，Then 被拒绝，即使会话未过期。
- Given 未登记的权限点，When 尝试绑定到角色，Then 拒绝。

**关联 API**：`POST /api/v1/roles`、`PUT /api/v1/roles/{id}/permissions`、`POST /api/v1/users/{id}/roles`

### REQ-D-003 可信属性与院系判断

**来源**：D-I03

**规则**

- 提供可信用户院系与范围授权。
- 院系自习室判断使用可信用户属性和主数据属性。
- 公共自习室不要求院系相同。
- 维修人员使用操作权限，不沿用学生预约资格。

**验收标准**

- Given 院系 A 学生声称属于院系 B，When 请求 B 的自习室，Then 拒绝且不采信伪造属性。
- Given 学生属于院系 A，When 预约公共自习室，Then 允许。

**关联 API**：`POST /internal/v1/auth/introspect`

### REQ-D-004 服务身份与来源绑定

**来源**：D-I04

**规则**

- 分别识别用户、模块服务和系统任务。
- 内部接口认证服务调用者。
- 事件来源与服务身份绑定，来源字段不能替代服务身份。
- 代表用户操作时同时验证服务和用户上下文。

**验收标准**

- Given M2 的服务令牌，When 提交来源为 M3 的事件，Then 拒绝。
- Given 普通用户令牌，When 调用内部事件接口，Then 返回 401 或 403。
- Given 有效服务令牌，When 调用授权接口，Then 允许并记录服务身份。

**关联 API**：`POST /internal/v1/auth/introspect`、内部事件接口

## 关联决策

- 账号由 `super_admin` 创建和授权。
- 本期不按院系拆分教室管理员，`room_admin` 的授权记录使用 `global` 范围。
- 会话令牌校验结果可缓存 30 秒，缓存到期后旧令牌失效。
