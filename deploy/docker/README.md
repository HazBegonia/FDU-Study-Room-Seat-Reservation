# Docker Compose

一条命令启动 MySQL、D、M1、M2、M3 和前端：

```bash
docker compose -f deploy/docker/docker-compose.yml up -d --build
```

服务端口：

| 服务 | 端口 |
|---|---|
| MySQL | 3306 |
| D | 8000 |
| M1 | 8001 |
| M2 | 8002 |
| M3 | 8003 |
| 前端 | 5173 |

前端由 nginx 提供静态文件，并把 `/svc/*` 反向代理到四个后端。打开 http://localhost:5173 即可使用，不需要另外运行 `npm run dev`。

查看日志：

```bash
docker compose -f deploy/docker/docker-compose.yml logs -f
```

停止并删除数据卷：

```bash
docker compose -f deploy/docker/docker-compose.yml down -v
```

CI 中的 `compose` job 会执行构建、启动、健康检查和 `tests/integration/compose_smoke.py`。
