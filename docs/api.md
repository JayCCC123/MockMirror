# API 参考

后端跑起来后,交互式文档在 `http://localhost:8010/docs`(Swagger UI)和 `/redoc`。
下面是端点速查表 + 关键请求/响应示例;字段全量定义见 `apps/api/app/schemas.py`。

生产环境要不要保留 `/docs` 对外可访问,看团队自己决定(现在没有关掉)。

## 登录与访问权限

除健康检查、注册和登录等公开接口外，练习、回答、音频和进步记录仅限所属账号访问。
缺少有效会话返回 `401`，访问不存在或属于其他账号的记录返回 `404`。
所有 POST 请求都需要 `X-MockMirror: 1` 请求头，包括录音上传。浏览器请求的 Origin 必须在
`CORS_ORIGINS` 中，并使用 `credentials: "include"`。播放跨域音频时使用 `crossOrigin="use-credentials"`。

注册和登录都接收 JSON，例如 `{"email":"demo@example.com","password":"example-only-password"}`。
密码需为 12 到 128 个字符。邮箱统一转小写，当前仅用作登录名。单个 API 进程对同一来源 IP
的注册和登录合计每分钟允许 15 次，超限返回 `429`。生产环境需在可信入口配置共享限流。

成功后返回账号邮箱，服务端设置有效期 7 天的 HttpOnly 会话 Cookie。退出时撤销当前会话。
本地 HTTP 仅允许回环地址使用非 Secure Cookie，生产要求 HTTPS。请勿将 Cookie 写入 URL 或浏览器本地存储。

## 端点一览

| Method | Path | 说明 |
|---|---|---|
| POST | `/auth/register` | 注册并登录，成功返回 `201`，邮箱重复返回 `409` |
| POST | `/auth/login` | 登录，凭据无效返回 `401` |
| GET | `/auth/me` | 获取当前账号邮箱 |
| POST | `/auth/logout` | 注销当前会话，返回 `204` |
| POST | `/sessions` | 创建一次练习(候选人信息 + 问题列表,问题留空则 AI 生成) |
| GET | `/sessions` | 查询当前账号的练习列表，可按姓名或邮箱进一步筛选 |
| GET | `/sessions/{session_id}` | 单次练习详情(含每题的回答 + 评估) |
| POST | `/questions/{question_id}/answer` | 上传该题的回答音频,异步跑转写+评估 pipeline |
| GET | `/questions/{question_id}/answer` | 轮询该题当前回答的处理状态/结果 |
| GET | `/answers/{answer_id}/audio` | 回放该回答的原始录音(报告页音频播放用) |
| GET | `/dashboard` | 按候选人聚合多次练习的趋势数据(给进步 dashboard 用) |
| GET | `/health` | 进程存活探针，不依赖数据库 |
| GET | `/ready` | 部署就绪探针，数据库可访问且练习归属字段存在时返回 200，数据库查询失败返回 503 |

## POST /sessions

请求:

```json
{
  "candidate_name": "小明",
  "job_title": "Backend Engineer",
  "jd_text": "负责后端 API 开发...",
  "questions": ["请介绍一下你自己"]
}
```

服务端从登录账号写入练习归属和邮箱。客户端传入的 `owner_id` 或 `candidate_email` 不会改变归属。
`questions` 留空时,后端会用 `job_title`/`jd_text` 调 LLM 生成 5 道题(见
`apps/api/app/services/question_gen.py`)。

响应 `201`,返回创建好的 session(含自动生成/传入的 questions 列表,`answer` 均为 `null`)。

## POST /questions/{question_id}/answer

`multipart/form-data`,字段名 `file`,支持 `.webm/.wav/.mp3/.m4a/.ogg/.mp4`,单文件 ≤25MB、
时长 ≤5 分钟(超限返回 `400`)。

文件扩展名须与实际容器格式一致。后端用 PyAV 解码首条音轨，按解码后的采样数检查时长，
支持浏览器录制时没有写入时长的 WebM/Opus。转写和语音分析共用 16 kHz 单声道采样，
回放保留上传的原始文件。格式不匹配、无法解码或没有音频采样时返回 `400`，保留上次回答。

响应 `202`(不是 `200`/`201`——处理是异步的):

```json
{ "id": 1, "status": "pending", "error_message": "", "transcript": "", "evaluation": null, ... }
```

`status` 会经历 `pending → processing → done|failed`。拿到 `202` 后轮询
`GET /questions/{question_id}/answer` 直到 `status` 变成 `done`(拿到转写+韵律指标+评估结果)
或 `failed`(`error_message` 里有失败原因)。同一题重新提交会替换掉旧的回答记录。

转写用本地 Whisper 跑(`WHISPER_MODEL_SIZE=off` 时返回空转写)。首次请求会触发模型权重下载,
所以第一条回答的 `processing` 时间会明显更长,之后走缓存。

`evaluation.weak_sentence`(转写原文里薄弱句子的原样子串,前端用来高亮定位)只有在 LLM 能
精确引用原文时才会非空,拿不准就是空字符串——不要假设它总有值。

## GET /answers/{answer_id}/audio

直接返回音频文件二进制(`Content-Type` 按扩展名推断),给 `<audio>` 标签当 `src` 用。
答案不存在或音频文件已被清理时返回 `404`。

## GET /dashboard

默认按当前账号查询，尚无练习时返回空的 `points`。可选的 `candidate_email` 或 `candidate_name`
仅在当前账号的练习中筛选，指定条件没有匹配记录时返回 `404`。
返回该候选人所有"至少有一题被评估过"的 session,按时间正序排列,每个 session 一个聚合数据点
(平均 STAR/结构/JD 匹配度、平均语速、填充词率、平均停顿时长),用于画进步趋势图。
