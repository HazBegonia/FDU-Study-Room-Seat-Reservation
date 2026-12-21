# FDU-Study-Room-Seat-Reservation

校园资源服务平台，包含 M1 自习座位预约、M2 整教室预约与审批、M3 物业报修，以及公共层 D。

当前已实现 M1 自习座位预约、M2 整教室预约与审批、M3 物业报修和 D 公共层，包含跨模块状态写回、前端管理页面、数据库迁移、Docker Compose 和 CI。需求、接口契约与数据库结构见 `spec/`，过程材料见 `docs/`。

## 快速开始

### 方式一：Docker（推荐）

要求：Docker Desktop（Windows 需要 WSL2）。

```bash
git clone https://github.com/HazBegonia/FDU-Study-Room-Seat-Reservation.git
cd FDU-Study-Room-Seat-Reservation

docker compose -f deploy/docker/docker-compose.yml up -d --build
```

打开 http://localhost:5173。前端、四个后端和 MySQL 都由 Compose 启动。

Compose 会自动创建四个数据库、执行迁移和 D 的种子，并构建前端静态文件。
详细说明见 [deploy/docker/README.md](deploy/docker/README.md)。

华为云按需 ECS 的单机演示部署使用独立配置，步骤见 [云端部署说明](deploy/docker/cloud/README.md)。

单台服务器同时运行测试和生产环境时，请参阅 [单机 CI/CD 操作与验收](docs/单机CI-CD.md)。GitHub 工作流位于 `.github/workflows/`，服务端的发布程序和 systemd 配置位于 `deploy/github-actions/`。

如果本机 3306 端口已被 MySQL 占用，先停止本机 MySQL，或把 compose 的端口改成 `3307:3306`。

### 方式二：本地原生开发

要求：Python 3.12、Node.js 22、MySQL 8。

首次运行需要建库、安装依赖、执行迁移和种子，完整命令见
[deploy/dev/README.md](deploy/dev/README.md)。

初始化完成后，日常启动：

```powershell
powershell -ExecutionPolicy Bypass -File deploy\dev\start-all.ps1
cd web
npm run dev
```

### 演示账号

下表密码适用于本地默认配置。云端部署使用独立生成的随机密码，见[云端部署说明](deploy/docker/cloud/README.md)。

| 账号 | 角色 | 密码 |
|---|---|---|
| `student1` | 普通学生 | `ChangeMe123!` |
| `roomadmin1` | 教室管理员 | `ChangeMe123!` |
| `ops1` | 运营管理员 | `ChangeMe123!` |
| `repair1` | 物业报修人员 | `ChangeMe123!` |
| `admin` | 超级系统管理员 | `ChangeMe123!` |

服务端口：D 8000、M1 8001、M2 8002、M3 8003、前端 5173。

## 文件目录

以下展示当前主要目录，省略 Git 元数据、本地工具运行目录和 `.gitkeep` 文件。

```text
/
├── AGENTS.md                     # 项目约定与 AI 协作规则
├── README.md                     # 项目介绍与目录导航
├── .gitignore                    # Git 忽略规则
├── .env.example                  # 环境变量示例
├── .github/
│   └── workflows/                # GitHub Actions 工作流
├── docs/                         # 设计草案、开发说明和课程材料
│   ├── 仓库文件组织计划.md        # 文件迁移、目录归属与实施计划
│   ├── m1/                       # M1 需求、架构、API、开发计划草案
│   ├── m2/                       # M2 需求、架构、API、开发计划草案
│   ├── m3/                       # M3 需求、架构、API、开发计划草案
│   ├── common/                   # 公共层 D、RBAC、共享约定
│   ├── reviews/                  # 汇报与评审材料
│   └── ethics/                   # 开发过程中的工程伦理记录
├── raw/
│   └── course/                   # 课程任务书等原始材料
├── spec/                         # 正式需求、接口契约、数据库结构与架构决策
│   ├── requirements/
│   │   ├── m1/
│   │   ├── m2/
│   │   ├── m3/
│   │   └── d/
│   ├── api/
│   │   ├── m1/
│   │   ├── m2/
│   │   ├── m3/
│   │   └── d/
│   │       ├── identity/         # 身份与权限契约
│   │       ├── catalog/          # 空间与座位主数据契约
│   │       ├── notification/     # 通知契约
│   │       └── audit/            # 审计契约
│   ├── schema/                   # 数据库表结构说明，按模块/子域拆分
│   └── decisions/               # 架构决策记录（ADR）
├── openspec/
│   ├── config.yaml              # OpenSpec 项目上下文与规则
│   ├── changes/                 # 变更提案、设计、任务与归档
│   └── specs/                   # OpenSpec 能力规格
├── services/                    # 后端模块
│   ├── m1-seat-booking/         # M1 自习座位预约（app/ + tests/）
│   ├── m2-room-booking/         # M2 整教室预约与审批（app/ + tests/）
│   ├── m3-repair/               # M3 物业报修工单（app/ + tests/）
│   └── d-common/                # 公共层 D
│       ├── app/
│       │   ├── main.py          # FastAPI 入口
│       │   ├── shared/          # 配置、数据库、错误、安全
│       │   ├── identity/        # 身份与权限
│       │   ├── catalog/         # 空间与座位主数据
│       │   ├── notification/    # 通知受理与投递
│       │   └── audit/           # 操作审计
│       ├── tests/               # 模块单元与接口测试
│       ├── alembic.ini
│       ├── pyproject.toml
│       └── Dockerfile
├── web/                         # Vue 前端
│   └── src/
│       ├── modules/
│       │   ├── m1/
│       │   ├── m2/
│       │   ├── m3/
│       │   └── common/          # 公共业务页面
│       ├── components/          # 跨模块 UI 组件
│       ├── router/              # 路由组装
│       └── lib/                 # 请求客户端等技术基础
├── migrations/                  # 版本化数据库迁移
│   ├── env.py                   # Alembic 环境
│   ├── script.py.mako           # 迁移模板
│   ├── versions/<服务>/          # 版本化迁移脚本
│   └── seed/                    # 幂等种子数据
├── tests/
│   ├── integration/             # 跨模块集成测试
│   ├── e2e/                     # 端到端流程测试
│   └── fixtures/                # 测试数据
├── deploy/
│   ├── docker/                  # 本地 Compose、MySQL 初始化及 cloud/ 云端单机部署
│   └── github-actions/          # 流水线辅助脚本，不存放工作流副本
└── wiki/
    ├── index.md                 # 知识库索引
    └── log.md                   # 知识库维护日志
```

## 文件放置约定

- `docs/` 保存设计讨论、草案和汇报材料；经评审的需求、API 契约、数据库结构与 ADR 放入 `spec/`。
- `spec/schema/` 保存与当前 Alembic 迁移和模型一致的数据库结构说明；结构变更时同步更新。
- `openspec/changes/` 管理具体变更的规划与任务，能力规格通过需求编号关联 `spec/`，不自行替代正式基线。
- 后端代码放入对应 `services/<模块>/app/`，模块测试放 `services/<模块>/tests/`；前端业务代码放入 `web/src/modules/`。D 按四个子域组织，作为单个服务部署。
- 模块单元测试靠近被测代码；根目录 `tests/` 用于跨模块集成、端到端验证及共享测试数据。
- GitHub Actions 工作流放入 `.github/workflows/`，部署文件放入 `deploy/`，数据库变更通过 `migrations/` 中的版本化脚本管理。

开发前请阅读 [AGENTS.md](AGENTS.md)；现有文件的具体去向和待确认事项见[仓库文件组织计划](docs/仓库文件组织计划.md)。
