# 需求追踪矩阵

- 状态：待小组评审
- 更新日期：2026-12-02
- 范围：当前需求基线 51 条

## 状态说明

| 标记 | 含义 |
|---|---|
| ✅ | 有对应实现和验证 |
| ⚠️ | 部分实现，缺口见 [known-gaps.md](known-gaps.md) |

本矩阵覆盖当前需求基线 **51 条**，其中 50 条有对应实现和验证，1 条部分实现。任务书工程化事项见 [known-gaps.md](known-gaps.md)。

## M1 自习座位预约

| 需求 | 状态 | 实现位置 | 验证位置 |
|---|---|---|---|
| REQ-M1-001 按条件搜索座位 | ✅ | `services/m1-seat-booking/app/booking/service.py` `list_spaces`/`list_bookable_seats`；`web/src/views/M1View.vue` 院系/插座筛选 | `tests/test_booking.py`、`test_stats.py` |
| REQ-M1-002 预约时段与时长 | ✅ | `booking/service.py` `validate_interval`；`app/shared/config.py` | `tests/test_booking.py` |
| REQ-M1-003 院系限制 | ✅ | `booking/service.py` `_check_department`；D `identity/service.py` `introspect` | `tests/test_booking.py` |
| REQ-M1-004 签到 | ✅ | `booking/service.py` `check_in`/`get_checkin_code`；`booking/router.py` | `tests/test_checkin.py` |
| REQ-M1-005 提醒 | ✅ | `booking/jobs.py`、`booking/service.py` `_notify`；D 通知服务 | `tests/test_jobs.py` |
| REQ-M1-006 违约 | ✅ | `booking/service.py` `process_no_shows` | `tests/test_jobs.py` |
| REQ-M1-007 历史复用 | ✅ | `booking/router.py` `/bookings/me`；`web/src/views/M1View.vue` 再次预约 | `tests/test_stats.py`、集成测试 |
| REQ-M1-008 运营统计 | ✅ | `booking/service.py` `space_stats`/`seat_stats`；`web/src/views/M1View.vue` 使用率列 | `tests/test_stats.py`、集成测试 |
| REQ-M1-009 座位状态来源 | ✅ | `booking/service.py` `create_restriction`/`release_restriction`/`seat_state`；`booking/models.py` | `tests/test_restrictions.py`、集成测试 |
| REQ-M1-010 并发预约 | ✅ | `booking/service.py` `_lock_seat`；`booking/models.py` `SeatMutex` | 顺序冲突测试覆盖 |

## M2 整教室预约与审批

| 需求 | 状态 | 实现位置 | 验证位置 |
|---|---|---|---|
| REQ-M2-001 申请权限门槛 | ✅ | `application/service.py` `create_application`/`_ensure_approver` | `tests/test_application.py` |
| REQ-M2-002 提交申请 | ✅ | `application/service.py` `_validate_interval` | `tests/test_application.py` |
| REQ-M2-003 多级审批 | ✅ | `application/service.py` `_flow_for_space`/`approve`/`set_approval_flow` | `tests/test_application.py` |
| REQ-M2-004 驳回/撤销 | ✅ | `application/service.py` `reject`/`cancel` | `tests/test_application.py`、集成测试 |
| REQ-M2-005 超时自动撤销 | ✅ | `application/service.py` `process_expired`；`app/scheduler.py` | `tests/test_application.py`、`test_scheduler.py` |
| REQ-M2-006 占用写回 | ✅ | `application/service.py` `approve`；`app/m1_client.py` | `tests/test_application.py`、`test_m1_client.py`；失败时保持 PENDING |
| REQ-M2-007 回滚 | ✅ | `application/service.py` `cancel`；`app/m1_client.py` | `tests/test_application.py`、集成测试 |
| REQ-M2-008 状态查询与撤销 | ✅ | `application/service.py` `get_application`/`cancel`；`web/src/views/M2View.vue` | `tests/test_application.py` |
| REQ-M2-009 幂等 | ✅ | 状态检查；M1 `create_restriction` 唯一约束 | `tests/test_application.py`、集成测试 |

## M3 物业报修

| 需求 | 状态 | 实现位置 | 验证位置 |
|---|---|---|---|
| REQ-M3-001 故障上报 | ✅ | `order/service.py` `create_order`；`order/schemas.py` | `tests/test_order.py` |
| REQ-M3-002 派单 | ✅ | `order/service.py` `assign_order` | `tests/test_order.py` |
| REQ-M3-003 维修中下架 | ✅ | `order/service.py` `start_order`；`app/m1_client.py` | `tests/test_order.py`、集成测试 |
| REQ-M3-004 超时升级 | ✅ | `order/service.py` `process_escalations`；`app/scheduler.py` | `tests/test_order.py`、`test_scheduler.py` |
| REQ-M3-005 完工提交 | ✅ | `order/service.py` `complete_order` | `tests/test_order.py` |
| REQ-M3-006 验收恢复 | ✅ | `order/service.py` `accept_order` | `tests/test_order.py`、集成测试 |
| REQ-M3-007 评价 | ✅ | `order/service.py` `rate_order` | `tests/test_order.py` |
| REQ-M3-008 多工单 | ✅ | `seat_restrictions` 按 `source_ref` 独立释放 | `tests/test_order.py`、集成测试 |
| REQ-M3-009 取消 | ✅ | `order/service.py` `cancel_order` | `tests/test_order.py` |
| REQ-M3-010 幂等 | ✅ | 状态检查；M1 写回去重 | `tests/test_order.py` |

## D 身份与权限

| 需求 | 状态 | 实现位置 | 验证位置 |
|---|---|---|---|
| REQ-D-001 登录与会话撤销 | ✅ | `identity/service.py` `authenticate`/`get_user_by_token`/`introspect` | `tests/test_auth.py` |
| REQ-D-002 角色权限与资源范围 | ✅ | `identity/service.py` `create_role`/`set_role_permissions`/`assign_role`；`web/src/views/RolesView.vue` | `tests/test_auth.py`；角色创建、权限配置和角色分配已实现 |
| REQ-D-003 可信属性与院系判断 | ✅ | `identity/service.py` `introspect`；M1 `_check_department` | `tests/test_auth.py`、M1 测试 |
| REQ-D-004 服务身份与来源绑定 | ✅ | `shared/deps.py` `require_service_token`；内部接口校验 | `tests/test_auth.py` 服务令牌用例 |
| REQ-D-017 自助注册与管理员审批 | ✅ | `identity/service.py` `create_registration_request`/`approve_registration_request`/`reject_registration_request`；`identity/router.py`；迁移 `d0004` | `tests/test_registration.py`；前端 `RegisterView.vue`、`UsersView.vue` |

## D 空间与座位主数据

| 需求 | 状态 | 实现位置 | 验证位置 |
|---|---|---|---|
| REQ-D-005 稳定标识与座位属性 | ✅ | `catalog/service.py`；`catalog/models.py` | `tests/test_catalog.py` |
| REQ-D-006 开放规则与日期例外 | ✅ | `catalog/service.py` `get_open_rules`/`replace_open_rules`；M1 `shared/time.py` | `tests/test_catalog.py`；周期规则、日期例外、无规则不开放 |
| REQ-D-007 授权维护与版本冲突 | ✅ | `catalog/service.py` `create_space`/`update_space`/`create_seat`/`update_seat`；`web/src/views/CatalogView.vue` | `tests/test_catalog.py` |
| REQ-D-008 基础启停与业务限制分离 | ✅ | D `status` 与 M1 `seat_restrictions` 分离 | `tests/test_catalog.py`、集成测试 |

## D 通知

| 需求 | 状态 | 实现位置 | 验证位置 |
|---|---|---|---|
| REQ-D-009 通知受理与业务职责 | ✅ | `notification/service.py` `create_notification`；`notification/router.py` | `tests/test_notifications.py` |
| REQ-D-010 持久幂等与内容冲突 | ✅ | `notification/service.py` `create_notification`/`_same_content`；模型唯一约束 | `tests/test_notifications.py` |
| REQ-D-011 重试、失效与可观测结果 | ✅ | `notification/service.py` `process_pending`；`sender.py`；`app/scheduler.py` | `tests/test_notifications.py`；重试、失败、过期与结果查询 |
| REQ-D-012 通知访问限制 | ✅ | `notification/service.py` `get_notification`/`list_my_notifications` | `tests/test_notifications.py`；收件人只能查看本人通知 |

## D 审计

| 需求 | 状态 | 实现位置 | 验证位置 |
|---|---|---|---|
| REQ-D-013 来源可信且可去重的审计事件 | ✅ | `audit/service.py` `create_event`/`_sensitive`；`audit/router.py` | `tests/test_audit.py`；字段、去重和敏感字段拦截 |
| REQ-D-014 业务变更与审计证据可靠保存 | ⚠️ | `audit/service.py` `create_event`；各模块 `audit_client.py` | `tests/test_audit.py`；尚无 outbox，业务侧审计失败被吞掉 |
| REQ-D-015 受限检索与数据最小化 | ✅ | `audit/service.py` `list_events`；`audit/router.py` | `tests/test_audit.py`；分页检索、敏感字段最小化和学生 403 |
| REQ-D-016 审计不能替代座位来源事实 | ✅ | 座位状态来自 M1 `seat_restrictions`；审计独立存储 | `tests/test_audit.py`、集成测试 |

## 跨模块

| 需求 | 状态 | 实现位置 | 验证位置 |
|---|---|---|---|
| REQ-INT-001 一个公共服务和四个公开子域边界 | ✅ | 四个服务目录、D 四个子域、HTTP 客户端 | 四服务四库、公开接口调用 |
| REQ-INT-002 依赖不可用不降级为放行 | ✅ | `d_client.py`/`m1_client.py` 返回 503 | 身份/主数据不可用返回 503 |
| REQ-INT-003 两条真实状态写回链路 | ✅ | M2 `m1_client.py`；M3 `m1_client.py`；M1 `seat_restrictions` | `tests/integration/test_cross_module.py` |
| REQ-INT-004 来源追溯和过期请求保护 | ✅ | M1 `create_restriction`/`release_restriction`/`seat_state` | 集成测试；来源追溯、幂等和旧请求不重新激活 |
| REQ-INT-005 可重建和可追踪的部署 | ✅ | `migrations/versions/`、D seed、`/health`、`/version` | 集成测试、Compose 冒烟；线上部署流程不在本条范围 |

## 维护约定

- 需求状态变化时，同时更新本表和对应需求文件的验收说明。
- 新增需求先进入 `spec/requirements/`，再补本表。
- 任务书工程化未完成项记录在 `known-gaps.md`。
- 跨模块或公共层需求变更需要受影响模块组确认后再更新本表。
