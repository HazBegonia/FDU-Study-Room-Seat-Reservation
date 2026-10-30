# API接口设计

覆盖M2业务、M2组负责的D-RBAC/D-Audit，以及M2调用M1/主数据/通知的依赖契约。技术规则遵循项目AGENTS；HTTP采用Bearer认证、code/msg/data响应和snake_case字段，资源接口使用GET/POST/PATCH等方法。

机器契约见同目录openapi.json，各操作通过owner标明负责组。各负责组按接口契约实现，并通过跨组联调和验收场景检查。

## 1 通用约定

- 用户接口：`Authorization: Bearer <user_access_token>`。公开教室查询和登录例外；不开放自助注册。
- 内部接口：`Authorization: Bearer <service_access_token>`；需代表用户在线判权时另带`X-User-Authorization: Bearer <user_access_token>`。两类令牌不能互换。服务身份限制允许module/source，内部接口不通过外部代理公开。
- JSON字段统一snake_case，枚举稳定英文。ID为不透明字符串，最长64，不接受浏览器指定申请人/角色。
- RFC3339时间带偏移，例如2026-11-02T14:00:00+08:00；时段[start_at,end_at)。相邻时段不冲突。
- 分页page从1开始，page_size默认10、最多50；超限400，不静默吞掉。固定排序created_at DESC,id DESC；统计默认最近30天、最多90天；审计默认最近7天、最多90天，时间过滤按received_at。起止参数须同时提供或同时省略，区间采用[start_at,end_at)。
- 响应统一`{code,msg,data,trace_id}`；成功code=0，HTTP状态仍区分200/201/202。失败使用正确4xx/5xx，不一律HTTP200。
- `Idempotency-Key`用于提交、审批、撤回、内部占用/释放/通知/审计写入。作用域为身份+方法+路由+键，同key同payload重放原响应，同key不同payload409。先鉴权再重放，撤权用户不能借重放绕过权限。API重放记录保留24小时；M1成功占用/释放来源记录保留365天，API重放窗口结束不清除来源去重。
- `X-Request-ID`为可选请求关联ID，服务生成trace_id返回。日志剔除所有令牌。请求体未声明字段拒绝，尤其applicant_id、status、roles等客户端自赋字段。
- 健康/版本端点由各服务提供`/healthz`、`/readyz`、`/version`，端口按Compose分配；不在统一业务契约中重复列7遍。

错误码：400/40000参数错误；401/40100未认证；403/40300无权限；404/40400资源不存在或不可见；409/40900状态/版本冲突；409/40901幂等键内容不同；409/40902时段冲突；409/40903申请已到期；429/42900限流；503/50300依赖不可用；500/50000内部错误。若M1业务冲突可明确同步传回则409；结果未知必须202保持CONFIRMING，而不是伪装409。

## 2 M2对前端提供

|方法|地址|权限及范围|主要输入|成功|
|---|---|---|---|---|
|POST|/api/m2/applications|m2.application.create；student与space_approver固定具备，super_admin也可申请但仍受业务状态规则限制|space_id,start_at,end_at,purpose,attendee_count|201申请|
|GET|/api/m2/applications|read_self/read_all；view=mine/all|view,status,page,page_size|200分页摘要|
|GET|/api/m2/applications/{application_id}|本人read_self或read_all|路径ID|200详情含审批历史|
|GET|/api/m2/approval-tasks|m2.approval.decide，按节点/scope过滤|page,page_size|200待办|
|POST|/api/m2/applications/{application_id}/decisions|m2.approval.decide，节点+scope；禁止自批及同人两级审批|decision,reason,expected_version|200更新或202处理中|
|POST|/api/m2/applications/{application_id}/cancel|m2.application.cancel_self，本人且待审，必须提供原因；super_admin可代撤待审申请，也必须提供原因|reason,expected_version|200 CANCELLED|
|GET|/api/m2/statistics|m2.statistics.read，space_approver/super_admin|start_at,end_at,可选space_id|200汇总|

公开教室列表/详情直接使用D主数据接口，不在M2重复维护教室表。申请人选择教室后由M2再次校验，不能信任前端之前查到的可用状态。

### 提交示例

```json
{
  "space_id": "space_r101",
  "start_at": "2026-11-02T14:00:00+08:00",
  "end_at": "2026-11-02T16:00:00+08:00",
  "purpose": "课程项目讨论",
  "attendee_count": 20
}
```

purpose去首尾空白后1—500字符，人数为1至容量的整数，不要求附件。开始时间距提交至少2小时、最多14天，起止对齐半小时；时长30分钟至4小时、不跨Asia/Shanghai自然日并在开放时间内。提交事务先锁applicant_guard，清理本人已到期PENDING_L1/L2并写outbox，再检查每人最多3条有效申请及自身时段不重叠；有效包括未到截止的待一级/待二级、确认中和尚未结束的已批准；过期待审不计入，CONFIRMING结果未知时仍计入。主数据不可用时503且不写申请；缺少可信院系或教室楼宇数据时40904且不写申请。

返回201示例：

```json
{
  "code": 0,
  "msg": "created",
  "data": {
    "application_id": "app_001",
    "applicant_id": "user_001",
    "space_id": "space_r101",
    "start_at": "2026-11-02T14:00:00+08:00",
    "end_at": "2026-11-02T16:00:00+08:00",
    "status": "PENDING_L1",
    "current_level": 1,
    "expires_at": "2026-11-02T13:30:00+08:00",
    "version": 1
  },
  "trace_id": "trace_001"
}
```

expires_at=min(created_at+24小时,start_at-30分钟)，提交时计算并固定；示例created_at为2026-11-02T09:00:00+08:00，因此截止13:30。每60秒扫描；审批/撤回/详情入口也即时判过期。用户不能指定applicant_id、department_id、expires_at或status。

### 审批示例

```json
{"decision":"APPROVE","reason":"符合教室使用条件","expected_version":1}
```

decision只能APPROVE/REJECT，REJECT原因去空白后1—500字符。一级校验申请人院系DEPARTMENT与approval_level=1；二级校验教室楼宇BUILDING与approval_level=2。super_admin对当前节点可跨院系/楼宇审批，无需额外scope；申请人不得自批，二级审批人不得等于一级通过者，super_admin同样遵守。级别与操作者由服务端决定。成功一级返回PENDING_L2；最终通过调用M1，确认成功APPROVED；未知202 CONFIRMING，客户端轮询详情。重复请求复用原幂等键；明确冲突后修复问题再提交新决定用新键和最新version，审批历史保留失败尝试。

超时扫描由后端worker执行，不提供前端设置状态接口。本人可撤回尚未到期的待一级/待二级申请，原因必填；super_admin可代撤，原因同样必填；原因去首尾空白后1—500字符，审计记录实际操作者。到期操作先置EXPIRED再返回40903。CONFIRMING和终态不可撤回；已批准不提供取消。驳回后不能修改原申请，重新申请生成新ID。

## 3 D身份与权限对前端提供

|方法|地址|权限/说明|
|---|---|---|
|POST|/api/d/auth/login|公开，限流；用户名/密码；返回access_token、token_type和expires_in|
|POST|/api/d/auth/logout|当前用户令牌失效，重复注销无业务副作用|
|GET|/api/d/auth/me|本人ID、显示名、角色、有效权限与scope，不含密码/令牌哈希|
|GET|/api/d/users|仅super_admin（对应d.user.manage）；分页查询|
|POST|/api/d/users|仅super_admin（对应d.user.manage）；受控创建账号，初始无业务角色；授权另走role-grants|
|GET|/api/d/users/{user_id}|本人d.user.read_self或super_admin；只允许必要信息|
|PATCH|/api/d/users/{user_id}|仅super_admin（对应d.user.manage）；更新显示名/禁用；不提供任意改密码/角色|
|GET|/api/d/permissions|super_admin；查询固定权限目录（只读）|
|GET|/api/d/roles|super_admin；查询RBAC中已登记的固定角色及其有效权限（只读）|
|PUT|/api/d/users/{user_id}/role-grants|仅super_admin；原子替换该用户完整固定角色授权集合，expected_version防覆盖；角色码须在迁移/幂等种子登记的固定角色白名单内|

权限code：`m2.application.create`、`m2.application.read_self`、`m2.application.read_all`、`m2.application.cancel_self`、`m2.approval.decide`、`m2.statistics.read`、`d.user.read_self`、`d.user.manage`、`d.role.manage`、`d.audit.read_self`、`d.audit.read_m3`、`d.audit.read_all`。这些权限覆盖M2和本组D子域；M1/M3业务权限在各自模块契约中管理。

M2本域定义的固定角色为`student`、`space_approver`、`super_admin`，其中只有`super_admin`是系统管理员。其他模块的业务角色及其权限由对应模块组定义，并通过迁移/幂等种子登记到共享RBAC目录；本API不规定这些业务角色的名称和权限。首轮角色/权限目录由迁移和幂等种子固定初始化，不提供POST/PATCH角色、编辑角色权限或继承关系的API。只有`super_admin`可创建/禁用账号及授予/替换固定角色；普通角色不能授予角色或权限。授予`super_admin`需显式确认并审计，必须保证至少保留一个未禁用且可登录的`super_admin`。未知角色、权限、scope默认拒绝。

role-grants示例：

```json
{
  "expected_version": 3,
  "grants": [
    {"role_code":"student","scope_type":"SELF"},
    {"role_code":"space_approver","scope_type":"DEPARTMENT","scope_id":"dept_cs","approval_level":1}
  ]
}
```

本例中student与space_approver是M2固定角色；space_approver的固定权限集合包含学生申请能力。DEPARTMENT/BUILDING与approval_level仅用于限制审批动作；普通space_approver只能查看与当前审批节点和授权范围匹配的申请，只有super_admin可全量查看。首轮不支持自定义角色、运行时修改角色权限或编辑继承关系。只有super_admin可以授予或替换已登记的固定角色；普通角色不能授予任何角色/权限。授予super_admin须显式确认并写审计，不允许通过并发授权移除最后一个有效超级管理员。

## 4 D服务间授权

`POST /internal/d/rbac/authorize`，调用方服务身份+X-User-Authorization。

请求：permission、可选resource（resource_id,owner_id,department_id,building_id,assignee_id,approval_level）。这些属性必须由调用服务从其可信资源取得，禁止直接转发浏览器同名字段。服务必须属于该permission允许的调用方。

响应200：allowed布尔、reason_code和principal。allowed=false是成功完成判权但没有权限，不是接口故障；调用业务接口应转403/404。用户会话过期返回401；D不可用503。用户信息包含user_id、角色和授权快照，便于本次请求决策，不能当永久缓存。

## 5 D操作审计

|方法|地址|身份/范围|
|---|---|---|
|POST|/internal/d/audit-events|仅已认证生产者；按module/action白名单，event_id去重|
|GET|/api/d/audit-events|read_self强制本人；read_m3强制M3；read_all全量；过滤不能扩大范围|
|GET|/api/d/audit-events/{event_id}|同样检查范围，越权404|

写入示例：

```json
{
  "event_id":"evt_001",
  "module":"M2",
  "actor_type":"USER",
  "actor_id":"user_002",
  "action":"m2.application.approve",
  "resource_type":"room_application",
  "resource_id":"app_001",
  "occurred_at":"2026-11-02T10:00:00+08:00",
  "result":"SUCCESS",
  "trace_id":"trace_001",
  "metadata":{"approval_level":1,"before_status":"PENDING_L1","after_status":"PENDING_L2"}
}
```

生产者由业务服务从真实认证上下文形成actor_id；超时worker使用actor_type=SYSTEM和服务ID。Audit根据服务身份校验module并保存producer_service。同event_id同payload返回原事件，同ID异payload409。内部生产者是信任边界，审计不能单靠一个JSON字段证明历史用户身份。

metadata只允许结构化白名单（审批级别、前后状态、原因码），不存原始请求体、口令、令牌、联系方式或全部申请用途。本人查询不意味着可看事件中他人的敏感字段，返回前脱敏。审计无修改/删除接口。

## 6 M2依赖其他组的契约

这些由相关组提供，M2不可擅自实现或改其数据库。

|提供者|方法与路径|关键内容|
|---|---|---|
|D主数据/M1组|GET /api/d/spaces|公开分页摘要，不包含占用用户个人信息|
|D主数据/M1组|GET /api/d/spaces/{space_id}|容量/开放信息；M2提交再校验|
|M1组|POST /internal/m1/room-occupancies|原子检查并占用，source=M2_APPROVAL，source_id，时段，accept_before_at|
|M1组|GET /internal/m1/room-occupancies/by-source|source+source_id查询真实结果|
|M1组|POST /internal/m1/room-occupancies/release|只释放source+source_id对应占用，重复安全|
|D通知/M3组|POST /internal/d/notifications|event_id,recipient_id,template_key,business_id,参数白名单，去重|

占用请求示例：

```json
{
  "space_id":"space_r101",
  "source":"M2_APPROVAL",
  "source_id":"app_001",
  "start_at":"2026-11-02T14:00:00+08:00",
  "end_at":"2026-11-02T16:00:00+08:00",
  "accept_before_at":"2026-11-02T13:30:00+08:00"
}
```

同一最终审批尝试内source/source_id与幂等键固定，禁止重试延长accept_before_at。M1明确冲突后再次审批产生新confirmation_attempt_id和新键，source_id仍为原申请；M1不能把失败尝试缓存为永久来源占用。M1仅接受M2服务写入M2_APPROVAL。创建成功返回occupancy_id和ACTIVE状态；普通404只表示查询时未发现记录，不能单独证明迟到请求不会创建占用。M1必须保证截止后拒绝迟到占用，并提供足以让M2确认该来源不再可能创建占用的查询结果。M1须保证同一source+source_id的创建、查询、释放在并发和重试下结果一致，不重复建立占用，释放不重建同来源占用且只影响指定来源；可通过事务、锁、唯一约束或其他方案实现，内部实现由M1组决定。释放RELEASED/NOT_FOUND均可200，但不能重建同来源占用。

M2通知收件人为申请人，模板为APPLICATION_SUBMITTED、APPLICATION_PENDING_L2、APPLICATION_APPROVED、APPLICATION_REJECTED、APPLICATION_EXPIRED或APPLICATION_CANCELLED。通知payload不含任意自由收件人地址，由recipient_id映射通知渠道；失败重试不推翻已成功审批。收到201只代表通知任务被持久接收，不代表邮件/消息已送达。

## 7 M3维修限制接口

维修限制采用内部接口`POST /internal/m1/space/disable`和`POST /internal/m1/space/enable`，由M1提供、M3通过服务身份调用。请求包含space_id、source=M3_REPAIR、source_id=workorder_id。M1分别记录每个工单；enable只解除本工单。禁止“没有任何来源关联的全室恢复”。M1/M3按该契约接入与验证。

## 8 身份、数据与故障参数

|事项|参数与行为|
|---|---|
|账号|不开放自助注册；super_admin建号并授予角色；授予student/space_approver前必须有department_id，学生不能自行修改院系|
|用户会话|随机256bit访问令牌，摘要存库，8小时过期；无刷新令牌；最多5会话，第6次登录吊销最早会话|
|登录保护|同账号15分钟内连续5次失败锁15分钟；同IP每分钟20次；密码12—128字符，Argon2id|
|服务调用|Authorization为服务令牌，X-User-Authorization为用户令牌；内部HTTP超时3秒，失败不默认放行|
|凭据轮换|服务凭据90天轮换，新旧重叠24小时；令牌不记日志，浏览器只在内存存储|
|恢复|worker每5秒处理；退避5/15/30/60/300秒，后续300秒；失败10次告警但继续重试|
|审计保留|在线180天、加密归档至接收后365天；只读查询在线数据，按received_at过滤，默认7天、最多90天|
|统计窗口|默认最近30天、最多90天；按预约时段与查询窗口重叠计数，start_at<end_at|

`POST /api/d/users`允许设置department_id；`PATCH /api/d/users/{user_id}`只供管理员更新档案/禁用。用户院系变化不改写既有申请保存的申请院系快照。User返回auth_version供授权集合替换。space_approver固定包含学生申请能力；其他模块角色的权限定义由对应模块组维护，不实现运行时继承配置。

## 9 业务错误码

|HTTP/code|含义|
|---|---|
|400/40010|提前量、开放时间或时区日期不合法|
|400/40011|未半小时对齐、时长不在30分钟至4小时或跨日|
|400/40012|人数或用途不合法|
|403/40301|禁止自批|
|403/40302|审批节点或scope不匹配|
|403/40303|同一人不得完成同申请两级审批|
|409/40904|申请人院系或教室楼宇等可信资料不完整|
|409/40905|已有3条有效申请|
|409/40906|申请人自己的有效时段重叠|

40900/40901/40902/40903分别为状态或并发冲突、幂等内容冲突、M1占用冲突、申请过期。资源不可见用404；服务间400/403属于接入错误，记录并告警，不伪装成业务冲突。接入错误保持CONFIRMING，保留恢复任务，每300秒再检查；修复凭据或部署后自动继续。M1已返回RELEASED时终止为REJECTED并标记OCCUPANCY_RELEASED，不重建同来源占用。

## 10 响应字段与前端行为

|对象|核心字段与含义|
|---|---|
|Application|application_id、applicant_id、applicant_department_id、space_id、building_id、start_at、end_at、purpose、attendee_count、status、current_level、expires_at、version、created_at、updated_at；成功占用后含occupancy_id，详情含approval_history|
|ApprovalRecord|attempt_id、approval_level、actor_id、decision、reason、result、created_at；失败尝试不得覆盖已完成的审批历史|
|User|user_id、username、display_name、department_id、disabled、auth_version；管理查询可含role_grants，不返回密码摘要|
|Role|role_id、code、name、permission_codes、version（不返回继承关系字段）|
|AuthorizeResult|allowed、reason_code、principal；有效用户无权时HTTP200且allowed=false，由业务接口转换403/404|
|AuditEvent|event_id、module、actor_type、actor_id、action、resource_type、resource_id、occurred_at、received_at、result、trace_id、producer_service、metadata|
|分页|data.total、data.list、data.page、data.page_size；页码越界返回空list，非法页参数400|

提交成功后跳转申请详情；一级通过显示待二级；202显示确认中，每5秒查详情，最多自动轮询2分钟，之后保留处理中提示并提供手动刷新；停止页面轮询不取消后端恢复。401跳登录，403显示权限不足，409刷新申请详情并显示具体原因。待审已过截止的详情应显示EXPIRED，即使60秒扫描尚未执行。

## 11 契约验收与维护

- 前端：按schema构造请求，解析201/202/403/409；不把一级通过当最终成功。
- RBAC：有效student合法提交201且无需升级；space_approver固定具备学生申请能力；未登录401，已登录但无M2申请权限的身份提交403；普通角色不能创建/编辑系统角色或授予系统权限；禁用/撤权对后续请求生效。
- Audit：student看不到他人；模块级审计权限不能通过module过滤扩大范围；伪造producer来源被拒。
- M1：相邻时段允许；重叠原子拒绝；相同key重试一次效果；M2释放不清M3；超过accept_before_at不受理新占用。
- CI：校验OpenAPI与实现一致；契约变更经spec/公共层2人评审；破坏兼容时显式版本化，不直接让其他模块失效。

接口文档、OpenAPI契约、实现和验收测试应保持一致；联调完成需附实际请求、结果和状态证据。
