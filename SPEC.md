# MockMirror — 产品 Spec

录 mock interview 音频,AI 转写后结构化分析:STAR 完整度、结构清晰度、JD 匹配度、填充词/语速/停顿,
逐题给改写建议;多次练习纵向对比进步。差异化:不做实时 copilot,只做赛后复盘。

8 周、2-3 人团队(LLM Engineer / Full-stack Engineer /(可选)Speech Engineer)。当前仓库已有一版
可跑的全栈 MVP 骨架(见 README),本 spec 定义把它做扎实、做出可展示数据所需的具体工作。

## 团队与分工

| 角色 | 人数 | 负责范围 |
|---|---|---|
| LLM Engineer | 1 | 评估 rubric、打分 pipeline、与真人面试官打分的一致性校准 |
| Full-stack Engineer | 1 | 上传/录音、报告页、进步 dashboard、部署 |
| Speech Engineer(可选) | 1 | 语音管道健壮性、韵律特征、(可选)说话人分离 |

三人不够时,Speech 相关工作由 Full-stack 兼顾;LLM Engineer 与 Speech Engineer 工作可并行,
互不阻塞。

## 现状(已完成)

- `apps/web`:Next.js 新建练习表单、逐题录音/上传、报告展示、进步 dashboard(recharts)
- `apps/api`:FastAPI,`/sessions` `/questions/{id}/answer` `/dashboard`;transcription(本地 faster-whisper,无需 API key)、
  prosody(librosa:语速/填充词/停顿)、evaluation(Claude/GPT-4o/本地 Ollama 可切换,STAR + 结构 + JD 匹配度 + 改写建议)
- Postgres(SQLAlchemy,当前 create_all 建表)、Docker Compose 本地起数据库、GitHub Actions CI(pytest + lint/build)
- 无说话人分离:MVP 是"逐题录一段自己的回答",单人音频不需要分离

## 待完成范围

### A. 评估引擎校准(W3-4 核心交付,LLM Engineer)

目标:评估 rubric 有说服力的数据支撑——"LLM 打分与真人面试官打分相关性达 X"。

- Rubric 文档:STAR 各维度(S/T/A/R 各 0-25)、structure_score、jd_match_score 的具体评分标准与
  锚点样例(什么样的回答算 20 分、什么样算 5 分)
- 校准数据集:20-30 段真实/模拟回答录音,覆盖不同岗位/不同质量水平
- 找 5 位真人面试官,对同一批回答独立打分(STAR + 结构 + JD 匹配度)
- 一致性分析 pipeline:跑 LLM 评估 vs 5 位人工评分,算相关系数(Pearson/Spearman)+ 评分分布对比,
  产出报告(数字 + 图)
- 根据校准结果迭代评估 prompt(`apps/api/app/services/evaluation.py`),重新测相关性,直到达到可接受阈值
- 问题生成质量:`question_gen.py` 生成的问题要覆盖 behavioral + 岗位相关技术/情景题,人工抽查质量

### B. 语音管道健壮性(W1-2 收尾 + 全程,Speech Engineer 或 Full-stack 兼)

- 音频上传校验:格式白名单、大小/时长上限、错误提示(现在无校验,任意文件都会尝试转写)
- 长音频不阻塞请求:转写+评估现在是同步阻塞在 HTTP 请求里,长回答(>30s)体验差——改成后台任务
  + 前端轮询/状态展示("分析中" → 完成)
- 填充词表 & 停顿阈值调优:用真实录音校正 `prosody.py` 里的 `FILLER_WORDS`、`PAUSE_THRESHOLD_SEC`、
  `SILENCE_TOP_DB`,补单元测试
- (可选/后续扩展)pyannote 说话人分离:支持上传完整双人面试录音(而非逐题单人录音)的场景

### C. 产品闭环打磨(W5-6,Full-stack Engineer)

- 候选人身份:现在纯靠"名字"字符串区分候选人,同名会混淆——至少加个简单的候选人识别机制
  (邮箱作为 ID,或轻量 auth)
- 练习历史页:按候选人列出所有历史 session(`GET /sessions?candidate_name=` 已有,缺前端页面)
- 报告页打磨:转写文本旁配音频播放、薄弱句子高亮定位
- 各页面 loading/empty/error 状态补齐(现在错误处理较简陋)
- 部署:前端 Vercel、后端+DB Railway,`.env` 走生产 secrets

### D. 真实用户与数据(W7-8,全员)

- 招募 30+ 同学试用,设计反馈表(易用性、评估准不准、改写建议有没有用)
- 收集"评估准确性 + 用户满意度"数据,产出对外可讲的量化结果
- 根据反馈做一轮 bug bash + 打磨

### E. 工程质量(贯穿全程)

- 后端测试补边界场景:超大文件、空音频、session/question 不存在等
- 前端组件测试(录音组件、dashboard 图表)
- API 文档:README 补 endpoint 清单 + 请求/响应示例,或接入自动生成的 OpenAPI 文档页

## 非目标

- 不做实时面试作弊型 copilot
- 不做完整用户体系/权限管理(超出 MVP 范围)
- 商业化不是本项目重点
