# 跨模块集成测试

这组测试会：

1. 在本地 MySQL 中创建 `campus_it_d`、`campus_it_m1`、`campus_it_m2`、`campus_it_m3`
2. 执行四个服务的 Alembic 迁移和 D 的种子
3. 启动真实的 D、M1、M2、M3 服务
4. 用真实 HTTP 和真实令牌验证跨模块链路

测试结束后会停止服务并删除测试库。

## 前置条件

- MySQL 8 正在运行
- 有一个可以建库的账号
- 当前 Python 环境已安装四个服务的依赖

## 本地运行

Git Bash：

```bash
IT_MYSQL_PASSWORD='你的MySQL密码' \
python -m pytest tests/integration -q
```

PowerShell：

```powershell
$env:IT_MYSQL_PASSWORD="你的MySQL密码"
python -m pytest tests/integration -q
```

可用环境变量：

| 变量 | 默认值 |
|---|---|
| `IT_MYSQL_HOST` | `127.0.0.1` |
| `IT_MYSQL_PORT` | `3306` |
| `IT_MYSQL_USER` | `root` |
| `IT_MYSQL_PASSWORD` | 无，必须设置 |

密码不会写入仓库。

## 覆盖内容

- M2 审批通过后 M1 座位不可预约，撤销后恢复
- M2 驳回不产生占用
- M3 开始维修后整室座位下架，验收后恢复
- 同空间两张维修工单独立释放
- 座位状态同时追溯 `M1_BOOKING` 和 `M3_REPAIR`
- 写回限制幂等
- 跨服务角色权限

## 说明

- 每个测试前会清空 M1/M2/M3 业务表，D 的用户和种子保留
- 测试使用随机端口启动服务，不会占用 8000–8003
- CI 中由 GitHub Actions 的 MySQL service 提供数据库
