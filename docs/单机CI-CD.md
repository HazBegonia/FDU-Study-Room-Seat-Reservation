# 单机 CI/CD 操作与验收

对应 AGENTS.md 第 7–9、11 节和 REQ-INT-003 至 REQ-INT-005。部署对象为 Web、D、M1、M2、M3。两个环境各使用一套 MySQL 8 和四个独立数据库。主机故障会同时影响两个环境。

| 环境 | Compose 项目 | HTTP 入口 | 数据卷 | 密钥文件 |
|---|---|---|---|---|
| 测试 | campus-test | 127.0.0.1:8080 | campus-test_mysql_data | /etc/campus-delivery/test.env |
| 生产 | campus-demo | 80 | campus-demo_mysql_data | /root/campus-secrets.env |

测试端口仅绑定服务器回环地址。可在服务器执行 `curl -fsS http://127.0.0.1:8080/svc/d/version`。四个服务分别走 `/svc/d/`、`/svc/m1/`、`/svc/m2/`、`/svc/m3/`。公网演示入口目前使用 HTTP，只使用演示数据。不得把数据库端口、服务令牌或密钥文件公开。

## 提交与测试

1. 功能分支 push 和 PR 执行 CI。四后端分别检查 Ruff、mypy、pytest、核心业务目录覆盖率 80% 和改动的可执行行覆盖率 70%。前端执行 vue-tsc、构建、ESLint 和 Vitest。新增的开发依赖供 ESLint 解析 Vue 与 TypeScript，构建产物不含这些工具。
2. 五项通过后执行真实 MySQL 集成测试，再执行 Compose 构建、冒烟、迁移重放、重复种子及再次冒烟。只有 GitHub 临时环境可以执行降级到 base 和删除临时卷。持久环境禁止执行这些清理步骤。
3. 经另一模块组评审后由人合并。涉及公共层、跨模块和 schema 的变更应取得所有受影响组确认。当前私有仓库缺少强制分支保护，必须保留 PR 评审记录。
4. main 的 push 才上传通过测试的五个镜像到该仓库的 GHCR 路径。CI 附件 `campus-release-<attempt>` 记录提交、迁移目录的 Git 对象和五个镜像摘要。测试及生产均按摘要使用镜像。保留发布所用的 GHCR 包和 Actions 附件，后者申请保存 90 天，实际期限受仓库设置影响。
5. `ECS delivery` 收到成功事件后，通过专用 Runner 和本地 Unix 套接字提交任务。服务端复核 CI 工作流、来源仓库、分支、提交和镜像摘要，拒绝过期提交。按环境串行执行，并通过主机文件锁保护整个部署与验证过程。
6. 显式执行四条 Alembic 迁移及 D 种子，再启动应用。校验五个容器的镜像 ID、四个后端的版本和健康状态。测试环境额外以演示账号运行 M2 和 M3 跨模块冒烟，使用空间 1 及两天后的时段，请避免在此测试空间留下未解除的限制。

## 生产审批与回退

1. 确认对应 CI 和 ECS 测试部署通过。在目标提交创建版本标签，如 `v1.0.0`。从服务器的 `/var/lib/campus-delivery/production.json` 确认当前 SHA。
2. 在 Actions 打开 **Request production release or rollback**，选择 main。操作选择 `release`，输入目标标签、该提交的 CI run ID 和当前生产提交。流水线会生成带模块、提交清单、迁移变化和镜像摘要的审批 Issue。
3. 独立审批人核查内容后，在该 Issue 单独回复其中的完整 `/approve` 命令。只有服务器 `/etc/campus-delivery/approvers` 名单中的其他人可以审批，初始名单仅含仓库所有者，因此第一次申请由另一名组员发起。审批不可编辑、不可重放，30 分钟内有效。生产版本已变化时须重新申请。
4. 发布前校验卷名、创建四库备份，再升级和检查。通过后 `production.json`、`released-<tag>.json` 记录版本及审批依据。服务切换期间可能短暂中断。升级应保持向后兼容，迁移失败时先核查备份和各库 revision，禁止直接改库。
5. 回退时使用相同工作流，选择 `rollback` 和曾成功发布的旧标签及其 CI run ID。再次审批。仅允许迁移目录一致的自动回退；切换后健康检查失败也只有在迁移一致时尝试恢复旧镜像。跨 schema 回退需要先评估数据兼容并制定独立恢复方案。机器原有的手工版本没有历史审批单，不能冒充已审批标签。

## 服务器配置与排障

- 受信代码以 root 所有、普通用户不可写的形式放在 `/opt/campus-delivery`，保留 `deploy/github-actions/`、`deploy/docker/cloud/` 和 `tests/integration/compose_smoke.py` 的相对路径。控制脚本和 Compose 配置须独立审查后再同步。Runner 不检出业务代码，也没有 Docker、sudo 或部署目录权限。
- 首次准备测试环境时，用 `python3 deploy/docker/cloud/init_env.py /etc/campus-delivery/test.env` 创建专属密钥。已有卷必须配回原密钥。将经过验证且包含 httpx 的 M2 镜像固定为本机 `campus-probe:local`，仅用于测试网络内的冒烟请求。
- 以独立用户 `campus-runner` 在 `/var/lib/campus-runner` 配置官方 Linux x64 Actions Runner，标签为 `campus-delivery`，并从其 `bin/runsvc.sh` 安装启动脚本。将本仓库三个 systemd 文件装入 `/etc/systemd/system` 后执行 `systemctl daemon-reload`、`systemctl enable --now campus-delivery.socket campus-runner.service`。注册令牌一次性使用，后续部署仅传递该次作业的短期只读凭据。仓库写权限仍需限制在可信组员内。
- 查看服务状态用 `systemctl status campus-runner.service campus-delivery.socket` 和 `journalctl -u 'campus-delivery@*' -n 80`。检查磁盘用 `docker system df`。备份在 `/var/lib/campus-delivery/`，保留当前及可回滚版本，不要对持久环境执行带卷删除的清理命令。
- 首次生产接管要求已有 `campus-demo` 健康运行，记录现有镜像的本地固定标签、真实 SHA、当前版本、迁移树对象和 run 0 到 `production.json`，并保留原始密钥。若从空机器搭建，先按云端部署说明初始化生产基线。未建立基线时生产任务会拒绝执行。

## 本次验证范围

在一台 4 核、8 GiB 的 Flexus 实例上保留原有六个生产容器，新增六个测试容器。使用服务器原有 c217d41 镜像进行部署演练，测试版本标记为 `bootstrap-c217d41`。原 D 镜像没有自动建表，登录首次返回 500。执行版本化迁移至 d0005 并重复执行种子后通过。测试环境重新部署后，逐一检查五个镜像 ID 和四个服务版本，通过整室占用、取消、报修下架和验收恢复。

变异验证只操作测试环境。将测试 Web 到 D 的反向代理临时改为返回 503，冒烟脚本在学生登录处失败。恢复原配置并重载后，同一脚本再次通过。生产容器未重启。GitHub Runner 已在线，非法部署请求返回 400。首次从 main 发布到 GHCR、自动拉取和生产审批回退仍需真实工作流记录验收。
