# 本地原生开发

不需要 Docker，直接在本机运行 MySQL、四个后端服务和前端。

## 前置条件

- Python 3.12
- Node.js 22
- MySQL 8，且本机有可用的 root 账号

## 1. 建库和账号

用 MySQL root 执行：

```bash
mysql -uroot -p < deploy/docker/mysql/init/01-databases.sql
```

这会创建：

- `campus_d`、`campus_m1`、`campus_m2`、`campus_m3`
- `d_user`、`m1_user`、`m2_user`、`m3_user`
- 每个账号只授予自己库的权限

## 2. 安装后端依赖

在仓库根目录：

```bash
python -m venv .venv
.venv/Scripts/pip install -e services/d-common
.venv/Scripts/pip install -e services/m1-seat-booking
.venv/Scripts/pip install -e services/m2-room-booking
.venv/Scripts/pip install -e services/m3-repair
```

Linux/macOS 把 `.venv/Scripts` 换成 `.venv/bin`。

## 3. 执行迁移和种子

Git Bash：

```bash
cd services/d-common
D_DATABASE_URL='mysql+pymysql://d_user:d_pass@127.0.0.1:3306/campus_d?charset=utf8mb4' \
../../.venv/Scripts/python -m alembic -c alembic.ini upgrade head
D_DATABASE_URL='mysql+pymysql://d_user:d_pass@127.0.0.1:3306/campus_d?charset=utf8mb4' \
../../.venv/Scripts/python -m app.seed

cd ../m1-seat-booking
M1_DATABASE_URL='mysql+pymysql://m1_user:m1_pass@127.0.0.1:3306/campus_m1?charset=utf8mb4' \
../../.venv/Scripts/python -m alembic -c alembic.ini upgrade head

cd ../m2-room-booking
M2_DATABASE_URL='mysql+pymysql://m2_user:m2_pass@127.0.0.1:3306/campus_m2?charset=utf8mb4' \
../../.venv/Scripts/python -m alembic -c alembic.ini upgrade head

cd ../m3-repair
M3_DATABASE_URL='mysql+pymysql://m3_user:m3_pass@127.0.0.1:3306/campus_m3?charset=utf8mb4' \
../../.venv/Scripts/python -m alembic -c alembic.ini upgrade head
```

PowerShell：

```powershell
Set-Location services\d-common
$env:D_DATABASE_URL="mysql+pymysql://d_user:d_pass@127.0.0.1:3306/campus_d?charset=utf8mb4"
..\..\.venv\Scripts\python.exe -m alembic -c alembic.ini upgrade head
..\..\.venv\Scripts\python.exe -m app.seed

Set-Location ..\m1-seat-booking
$env:M1_DATABASE_URL="mysql+pymysql://m1_user:m1_pass@127.0.0.1:3306/campus_m1?charset=utf8mb4"
..\..\.venv\Scripts\python.exe -m alembic -c alembic.ini upgrade head

Set-Location ..\m2-room-booking
$env:M2_DATABASE_URL="mysql+pymysql://m2_user:m2_pass@127.0.0.1:3306/campus_m2?charset=utf8mb4"
..\..\.venv\Scripts\python.exe -m alembic -c alembic.ini upgrade head

Set-Location ..\m3-repair
$env:M3_DATABASE_URL="mysql+pymysql://m3_user:m3_pass@127.0.0.1:3306/campus_m3?charset=utf8mb4"
..\..\.venv\Scripts\python.exe -m alembic -c alembic.ini upgrade head
```

D 的种子是幂等的，可以重复执行。

## 4. 启动后端

```powershell
powershell -ExecutionPolicy Bypass -File deploy\dev\start-all.ps1
```

脚本会启动：

- D：8000
- M1：8001
- M2：8002
- M3：8003

日志在 `deploy/dev/logs/`。

启动脚本默认开启进程内后台任务：

| 服务 | 任务 | 默认间隔 |
|---|---|---|
| D | 通知投递与重试 | 5 秒 |
| M1 | 预约提醒、超时违约 | 1 分钟 |
| M2 | 审批超时过期 | 60 秒 |
| M3 | 报修超时升级 | 60 秒 |

对应环境变量为 `D_ENABLE_SCHEDULER`、`M1_ENABLE_SCHEDULER`、`M2_ENABLE_SCHEDULER`、`M3_ENABLE_SCHEDULER`，间隔可用 `*_SCHEDULER_INTERVAL_SECONDS` 调整。

## 5. 启动前端

```bash
cd web
npm ci
npm run dev
```

打开 http://localhost:5173。

## 停止

```powershell
powershell -ExecutionPolicy Bypass -File deploy\dev\stop-all.ps1
```

## 环境变量

`start-all.ps1` 里写好了本地开发用的环境变量。需要改端口、数据库地址或令牌时，直接改脚本里的值。

完整变量列表见根目录 `.env.example`。
