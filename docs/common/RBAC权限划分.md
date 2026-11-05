# RBAC 权限划分

状态：草案。

## 角色

| 角色 | 标识 | 定位 |
|---|---|---|
| 普通学生 | `student` | 预约座位、提交教室申请、报修、验收、评价 |
| 教室管理员 | `room_admin` | 管理自习室、座位、开放时间、签到码，查看预约统计，审批整教室申请 |
| 运营管理员 | `operations_admin` | 只读查看预约、申请、工单和统计 |
| 物业报修人员 | `repair_staff` | 接单、开始维修、提交完工 |
| 超级系统管理员 | `super_admin` | 系统配置、角色授权、主数据、派单、超时升级、验收、全量查询 |

- 教室管理员继承 `student` 的基础能力，再叠加空间管理和审批权限。
- 本期不区分“自习室管理员”和“教室管理员”：`room_admin` 同时负责自习室、座位、开放时间和整教室申请审批。
- 运营管理员是只读角色，不继承预约、申请、报修的创建权限。
- 超级管理员拥有全部权限，负责系统配置和异常兜底。
- 前端显示名：`super_admin` 显示为“超级管理员”，`operations_admin` 显示为“运营人员（只读）”；角色代码和权限不变。

## 职责边界

| 角色 | 负责 | 不负责 |
|---|---|---|
| 学生 | 预约座位、提交教室申请、上报报修、验收本人上报的工单、评价 | 管理空间、审批、派单 |
| 教室管理员 | 管理自习室与座位、开放时间、签到码，查看预约统计，审批整教室申请 | 预约座位、提交教室申请、上报报修、维修执行 |
| 运营管理员 | 只读查看预约、申请、工单和统计 | 任何写操作 |
| 物业报修人员 | 接单、开始维修、提交完工 | 派单、验收、评价、管理空间 |
| 超级系统管理员 | 系统配置、角色授权、主数据、派单、超时升级、验收、审计查询 | 代替维修人员开始维修或提交完工 |

维修工单的“开始维修”和“提交完工”只允许被派单的维修人员执行。超级管理员可以改派、取消或验收，但不能代替维修人员操作。

## 权限点

| 模块 | 权限点 | 说明 |
|---|---|---|
| M1 | `m1.booking.create` | 创建预约 |
| M1 | `m1.booking.read_self` | 查看本人预约 |
| M1 | `m1.booking.read_all` | 查看全部预约 |
| M1 | `m1.seat.manage` | 管理座位状态 |
| M1 | `m1.checkin.scan` | 生成、查看签到码 |
| M1 | `m1.stats.read` | 查看预约统计 |
| M2 | `m2.application.create` | 提交教室申请 |
| M2 | `m2.application.read_self` | 查看本人申请 |
| M2 | `m2.application.approve` | 审批申请 |
| M2 | `m2.application.read_all` | 查看全部申请 |
| M3 | `m3.order.create` | 报修 |
| M3 | `m3.order.read_self` | 查看本人工单 |
| M3 | `m3.order.read_all` | 查看全部工单 |
| M3 | `m3.order.assign` | 派单 |
| M3 | `m3.order.process` | 接单与维修 |
| M3 | `m3.order.accept_self` | 验收本人上报的工单 |
| M3 | `m3.order.accept_all` | 验收全部工单 |
| M3 | `m3.order.rate` | 评价 |
| D | `d.user.manage` | 用户管理 |
| D | `d.role.manage` | 角色与授权 |
| D | `d.catalog.manage` | 空间与座位主数据 |
| D | `d.audit.read` | 查询审计 |
| D | `d.notification.read` | 查询通知 |

## 角色与权限

| 权限点 | student | room_admin | operations_admin | repair_staff | super_admin |
|---|---|---|---|---|---|
| `m1.booking.create` | ✓ | ✓ | | ✓ | ✓ |
| `m1.booking.read_self` | ✓ | ✓ | | ✓ | ✓ |
| `m1.booking.read_all` | | ✓ | ✓ | | ✓ |
| `m1.seat.manage` | | ✓ | | | ✓ |
| `m1.checkin.scan` | | ✓ | | | ✓ |
| `m1.stats.read` | | ✓ | ✓ | | ✓ |
| `m2.application.create` | ✓ | ✓ | | ✓ | ✓ |
| `m2.application.read_self` | ✓ | ✓ | | ✓ | ✓ |
| `m2.application.approve` | | ✓ | | | ✓ |
| `m2.application.read_all` | | ✓ | ✓ | | ✓ |
| `m3.order.create` | ✓ | ✓ | | ✓ | ✓ |
| `m3.order.read_self` | ✓ | ✓ | | ✓ | ✓ |
| `m3.order.read_all` | | | ✓ | ✓ | ✓ |
| `m3.order.assign` | | | | | ✓ |
| `m3.order.process` | | | | ✓ | ✓ |
| `m3.order.accept_self` | ✓ | ✓ | | ✓ | ✓ |
| `m3.order.accept_all` | | | | | ✓ |
| `m3.order.rate` | ✓ | ✓ | | ✓ | ✓ |
| `d.user.manage` | | | | | ✓ |
| `d.role.manage` | | | | | ✓ |
| `d.catalog.manage` | | ✓ | | | ✓ |
| `d.audit.read` | | | | | ✓ |
| `d.notification.read` | | | | | ✓ |

## 数据范围

| 角色 | 数据范围 |
|---|---|
| `student` | 本人 |
| `room_admin` | 全部空间（本期不按院系拆分） |
| `operations_admin` | 全量只读 |
| `repair_staff` | 派给自己的工单 |
| `super_admin` | 全量 |

授权记录包含 `scope_type`（`global` / `department` / `space`）与 `scope_id`。本期 `room_admin` 的授权记录使用 `global`，不按院系或空间拆分管理员。

## 授权与账号

- `super_admin` 由种子数据创建，首次登录后必须修改初始密码。
- 其他角色由 `super_admin` 授予，不写死在代码里。
- 角色与权限点存于 D 的 `roles`、`permissions`、`role_permissions`、`user_roles`。
- 停用账号或撤销角色后，新的授权请求立即使用最新结果。

## 校验位置

1. D 负责认证、角色与权限点判断，返回可信的用户 ID、院系、角色、权限与数据范围。
2. 业务模块在接口层再做一次资源归属校验，不采信请求体中的用户 ID、角色或院系。
3. 服务间调用使用 `X-Service-Token`，来源必须与服务身份绑定。
