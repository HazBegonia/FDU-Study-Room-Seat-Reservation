# 在按需 ECS 上部署单机演示环境

这套配置在一台 Linux ECS 上启动 MySQL、D、M1、M2、M3 和 Web。只有 Web 映射到主机的 80 端口。数据库和后端只在 Compose 网络内通信。停止 ECS 可暂停计算费用；云硬盘和公网 IP 等资源是否继续计费，以华为云订单页面为准。

## 先准备 ECS 和访问范围

1. 创建按需计费的 Linux ECS，系统盘需留出 Docker 镜像、构建缓存和 MySQL 数据空间。安装 Docker Engine、Docker Compose 插件、Git 和 Python 3，并启用 Docker 服务开机启动。
2. 在安全组中仅放通 Web 的 TCP 80；SSH 的 TCP 22 只允许你的固定公网 IP。不要放通 3306 或 8000–8003。
3. 把仓库克隆到 ECS。部署前确认所用提交，记下 `git rev-parse HEAD` 的输出，供演示和回退时对应版本。不要把本地密钥文件、`.git` 以外的私密文件或个人数据打进构建目录。

首次部署需要空的 MySQL 数据卷。MySQL 初始化脚本只在空卷上创建四个数据库和各自的账号；后端镜像启动时运行现有 Alembic 迁移。已有数据卷不能靠修改环境文件来重建账号或重设密码。

## 生成密钥并启动

在仓库根目录运行以下命令。将 `/home/ubuntu/campus-secrets.env` 换成 ECS 上仓库之外的绝对路径。生成器拒绝覆盖已有文件，创建时设置为仅当前用户可读写，且不会在终端打印随机值。

```bash
python3 deploy/docker/cloud/init_env.py /home/ubuntu/campus-secrets.env
stat -c '%a %n' /home/ubuntu/campus-secrets.env
bash deploy/docker/cloud/deploy.sh /home/ubuntu/campus-secrets.env
```

权限应显示 `600`。部署脚本先检查 Compose 配置，再构建现有 Dockerfile、启动六个服务并等待健康检查通过。之后访问 `http://ECS公网IP/`。首次构建和迁移需要一些时间；脚本失败时先查看下面的服务日志。

演示账号包括 `student1`、`roomadmin1`、`ops1`、`repair1` 和 `admin`。首次空卷启动时，它们共用密钥文件中的 `D_SEED_ADMIN_PASSWORD`。需要查看时在 ECS 终端运行 `grep '^D_SEED_ADMIN_PASSWORD=' /home/ubuntu/campus-secrets.env`，避免截图、分享终端输出或把文件加入 Git。若环境暴露给公网，尽量进一步限制 TCP 80 的来源 IP，且只使用演示数据。

## 查看状态并保留数据

下文在仓库根目录运行，`ENV_FILE` 指向前面生成的同一个文件：

```bash
ENV_FILE=/home/ubuntu/campus-secrets.env
docker compose --project-name campus-demo --env-file "$ENV_FILE" -f deploy/docker/cloud/docker-compose.yml ps
docker compose --project-name campus-demo --env-file "$ENV_FILE" -f deploy/docker/cloud/docker-compose.yml logs --tail=100
```

部署后检查六个服务健康状态，再通过 Web 完成一次登录和业务操作。`restart: unless-stopped` 使服务随 Docker 启动恢复；ECS 关机期间服务不可访问，开机后用上面的 `ps` 命令复查。MySQL 使用命名卷 `campus-demo_mysql_data` 保存数据。

需要停止容器但保留数据库时运行：

```bash
docker compose --project-name campus-demo --env-file "$ENV_FILE" -f deploy/docker/cloud/docker-compose.yml down
```

再次运行 `bash deploy/docker/cloud/deploy.sh "$ENV_FILE"` 即可启动。不要对已有数据执行 `down -v`；它会删除 MySQL 数据卷。要回退应用代码，检出先前记录的提交并重新运行部署脚本，仍需确认迁移是否支持该版本回退。

密钥文件保存在 ECS 本地，限制读取权限并做好安全备份。已有账号的密码不会因为修改 `D_SEED_ADMIN_PASSWORD` 自动改变。MySQL 用户密码也只在空卷首次初始化时写入；后续改密钥文件会使应用连接失败，密码轮换需另行制定迁移步骤。
