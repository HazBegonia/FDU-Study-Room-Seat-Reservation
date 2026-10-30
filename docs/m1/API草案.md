# M1 API 约定

状态：拟议契约，未实现、未冻结。供前端及 M2/M3/D 协调；全组统一规范后再形成 OpenAPI。

## 1. 通用约定
- 用户接口前缀 /api/v1/m1；服务调用前缀 /internal/v1/m1。internal 路径仍必须认证与授权。
- JSON，字段 snake_case；时间采用含时区偏移的 ISO 8601，例如 2026-11-01T14:00:00+08:00；业务时区 Asia/Shanghai。
- ID 为不透明字符串；用户身份从 D 提供的可信认证结果取得，不接受请求体中的 student_id 作为身份依据。认证协议待 D 确认。
- 分页建议 page=1、page_size=10，上限50，参考 M3 草案，最终待全组确认。时间区间建议 [start_at,end_at)。
- 成功响应包含 data、request_id；错误包含 error.code、error.message、request_id。
- 状态码：400 参数错误，401 未认证，403 无权限，404 资源不存在，409 状态或预约冲突，503 依赖不可用。
- 错误码建议 INVALID_TIME_RANGE、BOOKING_CONFLICT、ROOM_UNAVAILABLE、CHECK_IN_CLOSED、INVALID_CHECK_IN_CODE、DEPENDENCY_UNAVAILABLE。不得泄露其他学生身份。

## 2. 学生与运营接口
| 方法 | 路径（相对于 /api/v1/m1） | 输入/结果 | 对应需求 |
|---|---|---|---|
| GET | /seats/availability | start_at、end_at 必填；room_id、area_id、socket_type 可选；返回可约座位和属性 | F01/F02/F14 |
| POST | /reservations | seat_id、start_at、end_at；返回预约 id、状态、时间 | F03/F04 |
| POST | /reservations/{id}/check-in | room_code；返回签到状态与时间 | F05/F06 |
| GET | /me/reservations | 分页、可选状态/日期；返回本人历史 | F10 |
| GET | /me/violations | 分页；返回本人违约记录 | F09 |
| GET | /operations/occupancy | room_id、start_at、end_at；按权限返回占用及来源 | F12 |

同座复用：页面读取历史座位、让用户选择新时段，再调用 POST /reservations，仍需执行全部校验，不另建绕过检查的接口。主动取消规则尚未确认，暂不冻结取消接口。统计指标和配置接口归属待协调。

### 预约请求示例
```json
{"seat_id":"seat-001","start_at":"2026-11-01T14:00:00+08:00","end_at":"2026-11-01T16:00:00+08:00"}
```
建议预约与签到携带 Idempotency-Key；同一调用者、同一路径、同一 key 与相同请求重试返回同一结果，改变内容返回409。保存时长待确认。幂等不能替代数据库并发控制。

## 3. M2/M3 集成接口
| 方法 | 路径（相对于 /internal/v1/m1） | 约定 |
|---|---|---|
| PUT | /room-restrictions/{source}/{source_id} | 登记限制：room_id、start_at、end_at；source 为 M2 或 M3，M3 可使用 end_at=null 表示持续维修 |
| DELETE | /room-restrictions/{source}/{source_id} | 只释放对应业务来源的限制；重复释放返回204 |

source_id 是 M2 申请号或 M3 工单号。同一来源编号重复登记不新增记录；更改已有记录内容暂返回409，修改协议后续协调。M2 身份只能操作 M2 来源，M3 同理。M2 占用冲突时返回409，不应自动取消学生预约。M3 维修可与已有占用并存，其对已有预约的后续处理待确认。请求乱序与释放后迟到登记的处理需引入事件版本或终态记录，协议待确认。

## 4. M1 调用 D 所需能力
| 能力 | 拟需字段/结果（路径由 D 制定） |
|---|---|
| 用户与权限 | user_id、院系、角色/权限、资源范围 |
| 空间座位 | room_id、seat_id、区域、插座类型、开放时间、启用状态 |
| 通知提交 | event_id、recipient_id、通知类型、业务编号、内容；接收确认与去重 |
| 审计提交 | event_id、操作者、动作、业务编号、时间、结果 |

通知类型包括预约前提醒、迟到提醒、超时取消。M1 生成一次业务事件，D 的投递失败重试及兜底由双方约定。不能把接口调用成功等同于用户实际收到通知。

## 5. 待冻结项
认证协议、统一错误响应、分页、枚举、来源限制顺序控制、签到凭证提供方与防伪、取消政策、数据可见范围和依赖失败策略。当前接口待确认。

## 6. D 空间与座位主数据接口

前缀可/api/v1/d，字段可snake_case。用户请求可携带 Bearer token，服务间认证待确认。

| 方法与路径 | 使用者 | 作用 |
|---|---|---|
| GET /spaces | M1、M2、M3 | 按区域、类型、状态查询空间，返回 space_id、名称、类型、归属院系、状态 |
| GET /spaces/{space_id} | M1、M2、M3 | 查询空间详情 |
| GET /spaces/{space_id}/seats | M1、管理员 | 查询座位 ID、编号、插座类型、启用状态；实时占用由 M1 返回 |
| GET /spaces/{space_id}/opening-rules | M1、M2 | 查询空间开放时间与生效日期 |
| POST /spaces | 授权管理员 | 创建空间，生成 space_id，记录审计 |
| PATCH /spaces/{space_id} | 授权管理员 | 更新或停用空间，记录审计 |
| POST /spaces/{space_id}/seats | 授权管理员 | 新增座位，同空间内编号唯一 |
| PATCH /seats/{seat_id} | 授权管理员 | 更新座位属性或启用状态 |
| PUT /spaces/{space_id}/opening-rules | 授权管理员 | 修改开放规则，影响既有预约的规则待确认 |

返回示例：`{"data":[{"seat_id":"seat-001","space_id":"room-001","seat_no":"A01","socket_types":["fixed"],"status":"enabled"}],"request_id":"..."}`。上述维护操作需权限校验与审计，字段和响应结构待确认。

## 7. M3 需协调的接口
M3 草案提出 POST /api/m1/space/disable 和 /enable，参数 space_id、source=M3_REPAIR；本草案第3节建议按来源编号 PUT/DELETE。两种形式尚未达成一致。可增加 workorder_id 并保证重试幂等，以便多工单分别解除；同时确定调用失败后的重试、告警、补偿和乱序处理。不能假设服务间调用可直接使用学生 token。

M3 文档同时写了“小驼峰”和 workorder_id 下划线示例，需要等统一命名。角色文档正文提到 space_applicant，但清单未定义该角色，需 M2 确认。

