# 在 Railway 部署 FastAPI 和 PostgreSQL

本文覆盖 [#7](https://github.com/JayCCC123/MockMirror/issues/7)。先验证账号和练习能在重启后保留。录音存储、Vercel 和真实 AI 评估分别由 [#8](https://github.com/JayCCC123/MockMirror/issues/8)、[#9](https://github.com/JayCCC123/MockMirror/issues/9) 和 [#10](https://github.com/JayCCC123/MockMirror/issues/10) 跟踪。

## 创建服务

1. 在同一个 Railway 项目和环境里添加 [PostgreSQL](https://docs.railway.com/databases/postgresql) 与一个空的 API 服务。数据库保持私网访问。首次部署使用空库，不上传本地备份、账号或录音。
2. 在 API 服务设置中按下表配置[应用根目录](https://docs.railway.com/deployments/monorepo)、探针和重启策略，并设置下方变量。新服务使用平台的服务设置，避免使用已弃用的 [Config as Code](https://docs.railway.com/infrastructure-as-code#migrating-from-config-as-code)。
3. 将 API 服务连接到本仓库，选择已验证的部署分支或提交。合并后再将源切换为 `master`。保留 Dockerfile 自带的启动命令。API 监听平台注入的 `PORT`，本地缺省为 `8000`。
4. 确认部署详情应用了 `/ready` 探针，确认连接和迁移成功后，仅为 API 生成 HTTPS 域名。公开域名会开放注册，测试时只用合成数据。

| API 服务设置 | 值 |
|---|---|
| Root Directory | `/apps/api` |
| Dockerfile | 自动识别根目录下的 `Dockerfile` |
| Healthcheck Path | `/ready` |
| Healthcheck Timeout | 120 秒 |
| Restart Policy | 失败时重启，最多 3 次 |
| Serverless | 开启闲置休眠，首次唤醒可能较慢 |

## 首次验证用的变量

| API 变量 | 值或设置方法 |
|---|---|
| `DATABASE_URL` | 用 [Railway 变量引用](https://docs.railway.com/variables#reference-variables) 选择数据库的私网连接串。服务名为 `Postgres` 时填 `${{Postgres.DATABASE_URL}}`。 |
| `CORS_ORIGINS` | 在前端上线前设为 `[]`，之后仅列出可信前端的完整 HTTPS 来源。 |
| `WHISPER_MODEL_SIZE` | 在只验证 API 和数据库时设为 `off`，不触发模型下载。 |

此阶段不需要填写第三方 API 密钥。使用自定义问题验证数据库。关闭转写或没有评估配置时，不能据此判定 AI 已上线。跨站登录还需同站域名或同源代理。公开试用前要完成持久化、限流和双账号验收。

## 验收

- `GET /health` 确认进程可响应。`GET /ready` 通过应用使用的连接池检查练习归属字段，成功返回 `200`。数据库查询失败返回 `503`，响应不包含连接串或原始异常。启动时若迁移失败，容器可能在提供 HTTP 服务前就退出。
- 未登录访问 `GET /sessions` 应返回 `401`。按 [API 文档](api.md) 注册测试账号，退出后重新登录，携带会话创建带自定义问题的练习，记录返回的 ID。不要将 Cookie、密码或令牌贴到 Issue。
- 重新部署 API 后登录同一账号，确认仍能通过 `GET /sessions/{id}` 读到练习。只在隔离测试环境模拟数据库断连，验证 `/ready` 失败并在恢复后自动回到 `200`。
- Railway 的[部署健康检查](https://docs.railway.com/deployments/healthchecks)用于验收新版本。另行配置持续监控。

## 升级和回滚

已有数据库先确认有可恢复的备份。启动时会创建缺失的表，并为旧练习补上可空的 `owner_id`。归属不明确的历史数据保持隔离。

如果新版本无法通过就绪检查，检查数据库服务、变量引用和迁移日志。需要回滚时，在 Railway 的部署记录里重新部署上一个兼容当前表结构且包含账号隔离的版本。回滚应用不会撤销数据库变更。不要为排障删除生产表，或回退到不校验数据归属的版本。
