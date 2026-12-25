# MockMirror — AI 面试复盘教练

Based on MVP by [ZonaHu](https://github.com/ZonaHu), used with permission.

录下你的 mock interview,AI 告诉你哪句答崩了、为什么、该怎么改。

MVP 流程:创建练习(填目标岗位/JD,或自定义问题)→ 逐题录音回答 → 转写 + STAR/结构/JD 匹配度打分 +
填充词/语速/停顿分析 → 多次练习的进步 dashboard。

## Xinle Chen（[JayCCC123](https://github.com/JayCCC123)）的后续贡献

在 [PR #2](https://github.com/JayCCC123/MockMirror/pull/2) 中修复了浏览器录制的 WebM/Opus 音频上传时返回 HTTP 400 的问题。

- 后端改用 PyAV 解码并根据采样数计算时长，即使文件没有标注时长，也能拒绝超过五分钟的录音。Whisper 转写和语音分析共用解码结果，回放仍使用原始录音。
- 前端保留浏览器的录音格式和用户上传的文件名，在停止录音、录音出错或离开页面时释放麦克风。默认 API 端口也与 Docker 配置统一为 `8010`。
- 补充上传、分段回放和麦克风释放的回归测试，并在 Chromium 中用模拟麦克风验证了录音、上传、转写和回放的完整流程。

## 架构

- `apps/web` — Next.js (App Router),上传/录音、报告页、进步 dashboard
- `apps/api` — FastAPI,转写(本地 Whisper / faster-whisper,无需 API key)、韵律特征(librosa)、LLM 评估(Claude / GPT-4o / 本地 Ollama)、PostgreSQL

转写用本地 Whisper 模型跑,不调外部 API——首次运行下载权重,之后完全离线。模型大小在 `apps/api/.env` 配(`off` 跳过转写)。只有 `EVAL_PROVIDER=gpt-4o` 时才需要 `OPENAI_API_KEY`。

模型选择实测(12.5s 含技术词音频,CPU/int8):

| `WHISPER_MODEL_SIZE` | 质量 | 速度 | 适用 |
|---|---|---|---|
| `base`(默认) | 技术词会错(PostgreSQL→"PostGur SQL"、pytest→"PyDest") | ~1s、权重 ~150MB | 本地开发 / CI 快速跑通 |
| `large-v3` | 技术词准确 | CPU 约 1x 实时(5 分钟回答≈5 分钟);GPU 快 10-20 倍 | 真实转写质量 |

面试回答技术词多,要质量就用 `large-v3`(GPU 上配 `WHISPER_DEVICE=cuda` + `WHISPER_COMPUTE_TYPE=float16`)。

评估默认用 Claude,可切 `EVAL_PROVIDER=gpt-4o` 或 `ollama`(全本地、无需 key,需本机跑 Ollama,`EVAL_MODEL` 填如 `qwen2.5:7b`)。注意:本地小模型打分偏松、校准性弱于 Claude/GPT-4o——离线/隐私场景用,别用来做校准。

单人录音即可评估,不依赖说话人分离(pyannote)——因为 MVP 流程是"逐题录一段自己的回答",而不是上传一整段真实的双人面试录音。多人录音的说话人分离是可选的后续扩展,不在当前闭环里。

候选人用邮箱区分(`candidate_email`,避免同名混淆);音频转写+评估在后台异步跑(上传接口返回
`202` + `status: pending`,前端轮询直到 `done`/`failed`),避免长音频卡住上传请求。剩余待办见
[SPEC.md](SPEC.md)。

## 本地运行

### 1. 数据库 + 后端(Docker)

```bash
cp apps/api/.env.example apps/api/.env
# 转写默认用本地 Whisper(无需 key)。填 ANTHROPIC_API_KEY 才能出真实评估,
# 留空则评估返回占位结果。首次请求会下载 Whisper 权重(已挂 volume 缓存)。
docker compose up --build
```

后端跑在 `http://localhost:8010`(容器内部仍是 8000,避免和本机其他项目占用的 8000/5432 冲突),`GET /health` 可探活。数据库映射在宿主机 `5452` 端口。

### 2. 前端

```bash
cd apps/web
npm install
npm run dev
```

前端跑在 `http://localhost:3000`，默认向 `http://localhost:8010` 上传录音并请求 API。
如需使用其他后端地址，在 `apps/web/.env.local` 设置 `NEXT_PUBLIC_API_BASE_URL` 后重启前端。

### 不用 Docker 本地跑后端

```bash
cd apps/api
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# 需要本地 Postgres,或把 DATABASE_URL 换成你自己的实例
uvicorn app.main:app --reload --port 8010
```

## 评估 rubric 与校准

- [docs/rubric.md](docs/rubric.md) — STAR/结构/JD 匹配度的评分标准与锚点。**真人面试官和 LLM 用同一份**;
  改它必须同步改 `apps/api/app/services/evaluation.py` 的 `SYSTEM_PROMPT`,并重跑校准。
- [docs/calibration.md](docs/calibration.md) — 怎么建校准数据集、跑 LLM 打分、收真人打分、
  出"LLM vs 真人"相关性报告(`scripts/run_calibration.py`)。

## API 文档

后端跑起来后,`http://localhost:8010/docs` 是交互式 Swagger UI。端点清单 + 请求/响应示例见
[docs/api.md](docs/api.md)。

## 测试

```bash
cd apps/api && source .venv/bin/activate && python -m pytest -q
cd apps/web && npm run lint && npx tsc --noEmit && npm test && npm run build
```

## 部署

- 前端:Vercel(`apps/web` 作为 root directory)
- 后端 + Postgres:Railway,设置 `DATABASE_URL`、`OPENAI_API_KEY`、`ANTHROPIC_API_KEY`、`CORS_ORIGINS`
