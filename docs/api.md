# API 参考

后端跑起来后,交互式文档在 `http://localhost:8010/docs`(Swagger UI)和 `/redoc`。
下面是端点速查表 + 关键请求/响应示例;字段全量定义见 `apps/api/app/schemas.py`。

生产环境要不要保留 `/docs` 对外可访问,看团队自己决定(现在没有关掉)。

## 端点一览

| Method | Path | 说明 |
|---|---|---|
| POST | `/sessions` | 创建一次练习(候选人信息 + 问题列表,问题留空则 AI 生成) |
| GET | `/sessions` | 按 `candidate_email`(优先)或 `candidate_name` 查历史练习列表 |
| GET | `/sessions/{session_id}` | 单次练习详情(含每题的回答 + 评估) |
| POST | `/questions/{question_id}/answer` | 上传该题的回答音频,异步跑转写+评估 pipeline |
| GET | `/questions/{question_id}/answer` | 轮询该题当前回答的处理状态/结果 |
| GET | `/answers/{answer_id}/audio` | 回放该回答的原始录音(报告页音频播放用) |
| GET | `/dashboard` | 按候选人聚合多次练习的趋势数据(给进步 dashboard 用) |
| GET | `/health` | 存活探针 |

## POST /sessions

请求:

```json
{
  "candidate_name": "小明",
  "candidate_email": "xiaoming@example.com",
  "job_title": "Backend Engineer",
  "jd_text": "负责后端 API 开发...",
  "questions": ["请介绍一下你自己"]
}
```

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

`candidate_email` 或 `candidate_name` 二选一必传(都不传返回 `422`;候选人不存在返回 `404`)。
返回该候选人所有"至少有一题被评估过"的 session,按时间正序排列,每个 session 一个聚合数据点
(平均 STAR/结构/JD 匹配度、平均语速、填充词率、平均停顿时长),用于画进步趋势图。
