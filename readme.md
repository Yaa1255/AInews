# AInews 项目介绍与本机 Docker 部署指南（一键启动）

AInews 是一个“AI 资讯聚合 + 筛选 + 总结 + 入库 + 展示”的本机运行项目，包含三部分：
- **backend（FastAPI）**：负责采集/筛选/调用大模型生成摘要与标签，并将结果落库到 SQLite；提供 REST API 与 Swagger 文档。
- **frontend（Vite）**：提供网页端展示（资讯列表、标签等），通过调用 backend API 获取数据。
- **scheduler（cron）**：在容器内按固定时间自动触发 backend 的 pipeline 接口，实现“每天自动跑一次”。

> 该项目要求部署者自行提供 **DeepSeek API Key**。未配置 Key 时，backend 会拒绝启动（这是设计要求）。
> 项目源码：https://github.com/Yaa1255/AInews.git
---

## 1. 前置条件

请确保本机已安装并可用：

1) **Docker Desktop（Windows）**
- Docker 引擎模式：Linux（默认 `desktop-linux`）
- 能运行 `docker info` 且不报错

2) **Docker Compose**
- `docker compose version` 能输出版本

3) **网络**
- 首次构建需要拉取基础镜像（python、node、alpine）。若网络不稳定请多试或使用镜像源。

---

## 2. 项目目录要求

部署时请在项目根目录执行命令，目录结构至少包含：

```
AInews/
  docker-compose.yml
  .env                 # 需要你创建（不提交 git）
  outputs/             # 需要存在（用于 SQLite 持久化）
  Dockerfile           # backend
  requirements.txt
  ainews-frontend/     # frontend
  scheduler/           # scheduler
```

项目源码：https://github.com/Yaa1255/AInews.git
---

## 3. 必须配置：.env（DeepSeek Key）

backend 启动必须有 Key，否则会直接退出。

### 3.1 创建 `.env`
在项目根目录创建 `.env` 文件（与 docker-compose.yml 同级）。

内容示例：

```env
DEEPSEEK_API_KEY=你的deepseek_key
DEEPSEEK_API_BASE_URL=https://api.deepseek.com
DEEPSEEK_DEFAULT_MODEL=deepseek-chat
```

> 关键：`DEEPSEEK_API_KEY` 必须非空。

---

## 4. 必须准备：outputs（SQLite 落库目录）

backend 会把 SQLite 数据库写入 `./outputs`（通过 volume 挂载到容器 `/app/outputs`）。

### 4.1 创建 outputs 目录
在项目根目录执行（Windows）：

```bat
mkdir outputs
```

### 4.2 Windows 文件共享注意事项（很重要）
如果项目在 **非系统盘（例如 E:\）**，需确保 Docker Desktop 有权限访问该路径，否则可能出现：
- `sqlite3.OperationalError: disk I/O error`

请在 Docker Desktop 设置里允许共享对应盘符/目录（File Sharing 或 Resources 相关选项），然后 Apply & Restart。

---

## 5. 一键启动（构建 + 运行）

在项目根目录执行：

```bash
docker compose up -d --build
```

查看运行状态：

```bash
docker compose ps
```

正常情况下应看到：
- backend：Up（并映射 8000 端口）
- frontend：Up（并映射 5173 端口）
- scheduler：Up（定时任务容器）

---

## 6. 访问入口（验收）

### 6.1 前端页面（网页入口）
启动成功后，在浏览器打开：
- **http://localhost:5173**

> 如果你是在另一台设备访问（同一局域网），需要把 `localhost` 换成运行 Docker 的那台机器的 IP，并确保 5173 端口可达。

### 6.2 后端接口文档（Swagger）
打开：
- **http://localhost:8000/docs**

---

## 7. 手动触发一次 Pipeline（推荐验收）

接口需要 JSON body：
- `day`：`YYYY-MM-DD`
- `max_articles_per_source`：整数（如 100）

示例（把日期改成当天）：

```bash
curl -X POST "http://localhost:8000/api/v1/pipeline/run"   -H "accept: application/json"   -H "Content-Type: application/json"   -d '{
    "day": "2026-01-11",
    "max_articles_per_source": 100
  }'
```

如果你希望直接用 Swagger 触发：
- 打开 http://localhost:8000/docs
- 找到 `POST /api/v1/pipeline/run`
- Try it out → 填入 body → Execute

---

## 8. 定时任务（Scheduler）说明

scheduler 在容器内用 cron 定时调用：
- `POST http://backend:8000/api/v1/pipeline/run`

### 8.1 定时频率
当前定时配置在：
- `scheduler/crontab`

修改 crontab 后，需要重建 scheduler：

```bash
docker compose up -d --build scheduler
```

### 8.2 查看定时执行日志
定时输出写入容器内：
- `/var/log/cron.log`

查看：

```bash
docker compose exec scheduler sh -lc "tail -n 50 /var/log/cron.log"
```

---

## 9. 常见问题排查

### 9.1 backend 启动失败/不断重启
看日志：

```bash
docker compose logs --tail 200 backend
```

常见原因：
1) `.env` 未生效 / `DEEPSEEK_API_KEY` 为空  
2) `outputs/` 无写入权限（Windows 共享目录未授权）导致 `disk I/O error`

### 9.2 SQLite `disk I/O error`
优先检查：
- `outputs/` 是否存在
- Docker Desktop 是否允许共享项目所在盘符/目录
- 目录是否只读、是否被占用

### 9.3 前端访问不到后端
先确认 backend 可用：
- http://localhost:8000/docs

若 backend 可用但前端仍报错，请检查前端请求的 API 地址是否指向 `http://localhost:8000`（浏览器环境无法访问 docker 内部域名 `backend`）。

---

## 10. 常用命令

```bash
# 启动（构建 + 后台运行）
docker compose up -d --build

# 查看状态
docker compose ps

# 查看日志
docker compose logs -f backend
docker compose logs -f frontend
docker compose logs -f scheduler

# 停止并移除容器/网络
docker compose down

# 仅重建某个服务（例如 scheduler）
docker compose up -d --build scheduler
```

---

## 11. 卸载/清理（可选）

仅停服务：

```bash
docker compose down
```

如果你还想清理 SQLite 数据（会丢历史数据）：
- 删除 `outputs/` 下的 sqlite 文件即可。
