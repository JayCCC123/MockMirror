# calibration-pilot — 合成试点数据集

**这不是 issue #2 要的真实数据集。** 24 条回答全部是人工编写的转写文本(不是真人录音),
用途只有三个:

1. **流程演练**:让 `run_calibration.py check / score / report` 全链路在达标规模的数据上跑通,
   面试官打分的 CSV 流程也可以先用它彩排一遍。
2. **Rubric 锚点参考**:每条都标了 `expected_tier`,配合 [docs/rubric.md](../../../../docs/rubric.md)
   看"什么样的回答算 strong / medium / weak"。
3. **Prompt 迭代的回归集**(issue #4):改了 `SYSTEM_PROMPT` 后在这套固定文本上重跑,
   用 `compare` 子命令看分数分布/排序有没有朝预期方向移动。

## 为什么不能拿它出正式的相关性数字

- 文本是**写出来的**,不是说出来的——没有真实口语的犹豫、跑题、语病,LLM 打分难度被低估。
- `expected_tier` 是作者自标的,和 5 位独立面试官的共识不是一回事。
- 真实数据集(#2)必须是真录音 + 真转写,收够后**替换**这里,目录结构和 manifest 字段完全一致,
  工具链不用改。

## 结构

- 24 条:backend 9 / data 8 / pm 7;strong 9 / medium 9 / weak 6。
- 混入 5 条知识/动机题(`question_kind` 备注在 manifest `_comment`),按 rubric 的 N/A 规则
  STAR 应全 0——故意放进来测评估器守不守规则。
- 全部走 `transcript` 字段(跳过 ASR)。真录音放 `audio/` 并填 `audio_file` 即可走转写路径。

## 用法

```bash
cd apps/api && source .venv/bin/activate
python scripts/run_calibration.py check --dataset datasets/calibration-pilot   # 应达标
EVAL_PROVIDER=... python scripts/run_calibration.py score \
  --dataset datasets/calibration-pilot --out build/pilot_scores.json
```
