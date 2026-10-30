# FDU-Study-Room-Seat-Reservation

校园资源服务平台，包含 M1 自习座位预约、M2 整教室预约与审批、M3 物业报修，以及公共层 D。

当前已建立目录骨架，多个目录仅包含 `.gitkeep` 占位文件，尚不代表功能已经实现。已有设计文档仍保留在原位置，后续按[仓库文件组织计划](docs/仓库文件组织计划.md)逐步整理。

## 文件目录

以下展示当前主要目录，省略 Git 元数据、本地工具运行目录和 `.gitkeep` 文件。

```text
/
├── AGENTS.md                     # 项目约定与 AI 协作规则
├── README.md                     # 项目介绍与目录导航
├── .gitignore                    # Git 忽略规则
├── .agents/
│   └── skills/                   # 项目级 OpenSpec 技能
├── .github/
│   └── workflows/                # GitHub Actions 工作流目录（待配置）
├── docs/                         # 设计草案、开发说明和课程材料
│   ├── 仓库文件组织计划.md        # 文件迁移、目录归属与实施计划
│   ├── m1/                       # M1 文档（待迁入）
│   ├── m2/                       # M2 文档（待迁入）
│   ├── m3/                       # M3 文档（待迁入）
│   ├── common/                   # 公共层 D 文档（待迁入）
│   ├── reviews/                  # 汇报与评审材料（待迁入）
│   └── ethics/                   # 开发过程中的工程伦理记录
├── raw/
│   └── course/                   # 外部课程任务书等原始材料（待核对迁入）
├── spec/                         # 正式需求、接口契约和架构决策（待编写）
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
│   │       ├── resource/         # 空间与座位主数据契约
│   │       ├── notification/     # 通知契约
│   │       └── audit/            # 审计契约
│   └── decisions/               # 架构决策记录（ADR）
├── openspec/
│   ├── config.yaml              # OpenSpec 项目上下文与规则
│   ├── changes/                 # 变更提案、设计、任务与归档
│   └── specs/                   # OpenSpec 能力规格
├── services/                    # Go 后端模块（待实现）
│   ├── m1-seat-booking/         # M1 自习座位预约
│   ├── m2-room-booking/         # M2 整教室预约与审批
│   ├── m3-repair/               # M3 物业报修工单
│   └── d-common/
│       └── internal/
│           ├── identity/        # 身份与权限
│           ├── resource/        # 空间与座位主数据
│           ├── notification/    # 通知受理与投递
│           └── audit/           # 操作审计
├── web/                         # Vue 前端（待实现）
│   └── src/
│       ├── modules/
│       │   ├── m1/
│       │   ├── m2/
│       │   ├── m3/
│       │   └── common/          # 公共业务页面
│       ├── components/          # 跨模块 UI 组件
│       ├── router/              # 路由组装
│       └── lib/                 # 请求客户端等技术基础
├── migrations/                  # 版本化数据库迁移（待编写）
│   └── seed/                    # 幂等种子数据
├── tests/
│   ├── integration/             # 跨模块集成测试
│   ├── e2e/                     # 端到端流程测试
│   └── fixtures/                # 测试数据
├── deploy/
│   ├── docker/                  # Dockerfile、Compose（待配置）
│   └── github-actions/          # 流水线辅助脚本，不存放工作流副本
└── wiki/
    ├── index.md                 # 知识库索引
    └── log.md                   # 知识库维护日志
```

## 文件放置约定

- `docs/` 保存设计讨论、草案和汇报材料；经评审的需求、API 契约与 ADR 放入 `spec/`。
- `openspec/changes/` 管理具体变更的规划与任务，能力规格通过需求编号关联 `spec/`，不自行替代正式基线。
- 后端代码放入对应 `services/` 模块，前端业务代码放入 `web/src/modules/`。D 按四个子域组织，部署进程数和启动入口仍待团队统一。
- 模块单元测试靠近被测代码；根目录 `tests/` 用于跨模块集成、端到端验证及共享测试数据。
- GitHub Actions 工作流放入 `.github/workflows/`，部署文件放入 `deploy/`，数据库变更通过 `migrations/` 中的版本化脚本管理。

开发前请阅读 [AGENTS.md](AGENTS.md)；现有文件的具体去向和待确认事项见[仓库文件组织计划](docs/仓库文件组织计划.md)。
