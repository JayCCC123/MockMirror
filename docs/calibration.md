# 校准 Runbook — issues #2 / #3 / #4

目标:产出一句**有数据支撑**的话——"LLM 评估与真人面试官打分的相关性达 X"。

工具链已经建好并验证过,**剩下的是收数据**(录音 + 找 5 位面试官打分)。跑法见下。

前置:读 [rubric.md](rubric.md)。真人和 LLM 必须用同一把尺,否则相关性没有意义。

想先彩排一遍再收真数据:`apps/api/datasets/calibration-pilot/` 是一套 24 条的**合成**试点数据集
(过覆盖线、含 N/A 题),可以拿它跑通 check → score → report 全流程、演练面试官打分的 CSV 填法,
也可当"什么算 strong/medium/weak"的锚点参考。**它出的数字不能对外引用**,理由见其 README。

---

## 一、准备数据集(#2)

目录结构:

```
<dataset_dir>/
  manifest.json        # 每条 clip 一个条目
  audio/               # manifest 引用的录音
  human_scores.csv     # 面试官填(见第三步)
```

`manifest.json` 的形状参考 [`apps/api/tests/fixtures/calibration/manifest.json`](../apps/api/tests/fixtures/calibration/manifest.json)(3 条的示例):

```json
{
  "clips": [
    {
      "clip_id": "backend_strong_001",
      "audio_file": "backend_strong_001.wav",
      "question": "讲一个你解决过的技术难题。",
      "job_title": "Backend Engineer",
      "jd_text": "负责高并发 API 的设计与优化。",
      "role_family": "backend",
      "expected_tier": "strong"
    }
  ]
}
```

- `clip_id` 唯一;面试官打分时用的就是这个 id,**别中途改**。
- `audio_file` 和 `transcript` 至少有一个。给了 `transcript` 就跳过 ASR 直接打分(方便快速迭代)。
- `expected_tier` ∈ `strong` / `medium` / `weak`——**三档都要有**,否则分数没有区分度,相关性算出来是噪声。
- `role_family` 用来检查岗位覆盖。

**#2 的达标线**:≥20 条、≥3 个 `role_family`、三档 tier 齐全。随时自查:

```bash
cd apps/api && source .venv/bin/activate
python scripts/run_calibration.py check --dataset <dataset_dir>
```

达标才 exit 0。没达标会列出缺什么。

---

## 二、跑 LLM 打分(#3 前半)

用**产品同款代码路径**打分(同一个 `evaluation.evaluate()`、同一个 prompt),
所以报出来的相关性 = 用户实际拿到的评估的相关性。

```bash
# 校准要用真实评估模型,别用 EVAL_PROVIDER=ollama
export ANTHROPIC_API_KEY=...
python scripts/run_calibration.py score \
  --dataset <dataset_dir> \
  --out build/llm_scores.json
```

- 没配 key 会全部返回 stub,脚本会**直接报错退出**,不会让你拿着占位分去算相关性。
- 结果缓存到 json:打分要烧钱,报告要反复出,所以 score 和 report 分开。
- 本地 Ollama 打分**不能**用来做校准(小模型打分偏松,见 [README](../README.md));它只是离线跑通产品用的。

---

## 三、收真人打分(#3 后半,**这步需要人**)

5 位面试官,拿同一批 clip、同一份 [rubric.md](rubric.md),**各自独立**打(别互相看,否则天花板虚高)。

填成 `human_scores.csv`,一行一个 (clip, rater):

```csv
clip_id,rater_id,star_situation,star_task,star_action,star_result,structure_score,jd_match_score
backend_strong_001,alice,24,22,24,23,90,88
backend_strong_001,bob,23,20,25,24,88,85
```

加载时会强校验:分数越界、空格子、重复打分都直接报错——**空格子不会被当成 0**
(静默补零会拉低相关性,看起来像模型不行,实际是数据脏)。

---

## 四、出报告(#3 交付物)

```bash
python scripts/run_calibration.py report \
  --dataset <dataset_dir> \
  --llm-scores build/llm_scores.json \
  --human-scores <dataset_dir>/human_scores.csv \
  --out docs/calibration-report.md
```

产出每个维度的:Pearson r、Spearman ρ、**人类互评 r(天花板)**、LLM 均分、人工均分、偏差。

### 怎么读

- **以 Spearman ρ 为主**。招聘看的是排序("谁答得更好"),不是绝对分。
- **对着天花板读 r,别对着 1.0 读**。5 个面试官自己只有 ρ=0.65,LLM 到 0.6 就已经接近人类水平了;
  硬追 0.9 是在拟合噪声。**报告里引用相关性时,一定同时引用天花板**,否则数字会被误读。
- **偏差单独看**。相关性对整体平移不敏感——模型可能排序全对但一律多给 20 分。
  这只在偏差列暴露。偏差大 → 调 prompt 分档措辞(#4),不用动 rubric 结构。
- 某维度显示 `n/a`:要么 clip 少于 3 条,要么该维度所有分都一样(比如全是知识题导致 STAR 全 0)。
  这是"无法计算",不是 0。

---

## 五、迭代 prompt(#4)

拿报告里暴露的问题改 `apps/api/app/services/evaluation.py` 的 `SYSTEM_PROMPT`:

- **某维度 ρ 低** → 该维度的分档描述不够可操作,补锚点样例。
- **偏差大** → 分档措辞太松/太紧,调 wording。
- **STAR 高分挤在一起** → 大概率是晕轮效应,强调"各维度独立打"。

改完**重跑 score**,然后用 `compare` 出前后对照表(每轮的 llm_scores.json 都留着,别覆盖):

```bash
python scripts/run_calibration.py compare \
  --human-scores <dataset_dir>/human_scores.csv \
  --a build/llm_scores_v1.json --b build/llm_scores_v2.json \
  --label-a "初版 prompt" --label-b "补锚点后" \
  --out docs/calibration-compare.md
```

给出每个维度的 Δρ 和 Δ偏差。判定标准:**Δρ 为正、偏差绝对值变小**才算改进;偏差从 +15
翻到 -15 不是改进,是换方向错。两轮必须对同一份人工 CSV,否则差异里混着数据变化。
一般要 2-3 轮才收敛,不要求一次到位,但要有对比数据。

**rubric.md 和 SYSTEM_PROMPT 必须同步改**,否则真人和 LLM 用的尺不一样,相关性作废。

---

## 六、验证状态

工具链已用 3 条示例 clip + 2 位模拟打分者端到端跑通(真 LLM 打分 → 真相关性 → 真报告)。
`tests/test_calibration.py` 覆盖了相关性数学:完美一致=1.0、排序反转 ρ=-1.0、
零方差报 undefined 而非 0、偏差能抓出"排序对但一律给高分"的模型、天花板只由真人算。

**样本量 n=3 的数字没有统计意义**——机制是通的,数字要等真实数据集(#2)和真人打分(#3)。
