"""LLM-vs-human agreement statistics (issue #3).

Three numbers matter, and reporting only the first one is misleading:

1. LLM vs human-consensus correlation — "does the model rank answers like the
   panel does".
2. Inter-rater correlation among the humans themselves — the CEILING. If five
   interviewers only agree with each other at r=0.6, an LLM at r=0.55 is doing
   about as well as a human, and chasing r=0.9 is chasing noise.
3. Bias — the mean signed gap. Correlation is invariant to a constant offset, so
   a model can rank perfectly while scoring everyone 20 points too generously.
   That shows up here and nowhere else.
"""

import itertools
import math
from dataclasses import dataclass, field

from scipy import stats

from app.calibration.human_scores import SCORE_FIELDS, HumanRating, mean_scores_by_clip

# star_total is derived, but it's the headline number on the report, so it gets
# correlated alongside the raw dimensions.
REPORT_FIELDS = [*SCORE_FIELDS, "star_total"]


@dataclass
class FieldAgreement:
    field_name: str
    n: int
    pearson: float | None = None
    spearman: float | None = None
    llm_mean: float | None = None
    human_mean: float | None = None
    bias: float | None = None  # llm_mean - human_mean; >0 means the LLM is lenient
    inter_rater_pearson: float | None = None  # the ceiling, None if <2 raters
    note: str = ""


@dataclass
class AgreementReport:
    fields: list[FieldAgreement] = field(default_factory=list)
    n_clips: int = 0
    n_raters: int = 0

    def by_name(self, name: str) -> FieldAgreement | None:
        return next((f for f in self.fields if f.field_name == name), None)


def _corr(x: list[float], y: list[float]) -> tuple[float | None, float | None, str]:
    """Pearson + Spearman, with the degenerate cases handled explicitly rather
    than leaking scipy's nan/warning."""
    if len(x) < 3:
        return None, None, "need >=3 clips for a meaningful correlation"
    if len(set(x)) == 1 or len(set(y)) == 1:
        # Zero variance on a side — e.g. every clip scored STAR 0 because the
        # questions were all knowledge questions (the N/A rule). Correlation is
        # undefined, not zero.
        return None, None, "no variance in one series — correlation undefined"

    pearson = float(stats.pearsonr(x, y).statistic)
    spearman = float(stats.spearmanr(x, y).statistic)
    if math.isnan(pearson):
        pearson = None
    if math.isnan(spearman):
        spearman = None
    return pearson, spearman, ""


def _inter_rater(ratings: list[HumanRating], clip_ids: list[str], field_name: str) -> float | None:
    """Mean pairwise Pearson across raters, over clips both raters scored."""
    by_rater: dict[str, dict[str, float]] = {}
    for r in ratings:
        value = (
            sum(r.scores[f] for f in SCORE_FIELDS[:4])
            if field_name == "star_total"
            else r.scores[field_name]
        )
        by_rater.setdefault(r.rater_id, {})[r.clip_id] = value

    correlations: list[float] = []
    for a, b in itertools.combinations(sorted(by_rater), 2):
        shared = [c for c in clip_ids if c in by_rater[a] and c in by_rater[b]]
        if len(shared) < 3:
            continue
        xs = [by_rater[a][c] for c in shared]
        ys = [by_rater[b][c] for c in shared]
        if len(set(xs)) == 1 or len(set(ys)) == 1:
            continue
        value = float(stats.pearsonr(xs, ys).statistic)
        if not math.isnan(value):
            correlations.append(value)

    return sum(correlations) / len(correlations) if correlations else None


def compute_agreement(
    llm_scores: dict[str, dict],
    human_ratings: list[HumanRating],
) -> AgreementReport:
    """llm_scores: clip_id -> {field: score}, as produced by run_llm_scoring."""
    human_means = mean_scores_by_clip(human_ratings)

    # Only clips scored by BOTH sides are comparable.
    clip_ids = sorted(set(llm_scores) & set(human_means))
    report = AgreementReport(
        n_clips=len(clip_ids),
        n_raters=len({r.rater_id for r in human_ratings}),
    )

    for field_name in REPORT_FIELDS:
        llm_values = [float(llm_scores[c][field_name]) for c in clip_ids]
        human_values = [float(human_means[c][field_name]) for c in clip_ids]

        pearson, spearman, note = _corr(llm_values, human_values)
        llm_mean = sum(llm_values) / len(llm_values) if llm_values else None
        human_mean = sum(human_values) / len(human_values) if human_values else None

        report.fields.append(
            FieldAgreement(
                field_name=field_name,
                n=len(clip_ids),
                pearson=pearson,
                spearman=spearman,
                llm_mean=llm_mean,
                human_mean=human_mean,
                bias=(llm_mean - human_mean) if (llm_mean is not None and human_mean is not None) else None,
                inter_rater_pearson=_inter_rater(human_ratings, clip_ids, field_name),
                note=note,
            )
        )
    return report


def format_markdown(report: AgreementReport, model_name: str = "") -> str:
    def fmt(v: float | None, digits: int = 2) -> str:
        return "n/a" if v is None else f"{v:.{digits}f}"

    lines = [
        "# LLM-vs-人工打分一致性报告",
        "",
        f"- 评估模型:`{model_name or 'unknown'}`",
        f"- 参与打分的面试官:{report.n_raters} 位",
        f"- 可比对的 clip 数:{report.n_clips}",
        "",
        "| 维度 | Pearson r | Spearman ρ | 人类互评 r(天花板) | LLM 均分 | 人工均分 | 偏差 |",
        "|---|---|---|---|---|---|---|",
    ]
    for f in report.fields:
        lines.append(
            f"| `{f.field_name}` | {fmt(f.pearson)} | {fmt(f.spearman)} | "
            f"{fmt(f.inter_rater_pearson)} | {fmt(f.llm_mean, 1)} | {fmt(f.human_mean, 1)} | "
            f"{fmt(f.bias, 1)} |"
        )

    notes = [f"- `{f.field_name}`:{f.note}" for f in report.fields if f.note]
    if notes:
        lines += ["", "## 说明", *notes]

    lines += [
        "",
        "## 怎么读这张表",
        "",
        "- **Pearson r** 看线性一致,**Spearman ρ** 看排序一致。招聘场景更关心排序,以 ρ 为主。",
        "- **人类互评 r 是天花板**。LLM 的 r 接近它就说明模型已经和人一样可靠;",
        "  人类自己只有 0.6,却要求 LLM 到 0.9,是在追噪声。",
        "- **偏差**是 LLM 均分减人工均分。相关性对整体平移不敏感——排序全对但一律多给 20 分,",
        "  只会在这一列暴露。偏差大就调 prompt 的分档措辞(见 issue #4),不用动 rubric 结构。",
    ]
    return "\n".join(lines) + "\n"


def format_comparison_markdown(
    report_a: AgreementReport,
    report_b: AgreementReport,
    label_a: str = "before",
    label_b: str = "after",
) -> str:
    """Side-by-side of two prompt/model rounds against the SAME human ratings —
    the before/after evidence issue #4 asks for."""

    def fmt(v: float | None, digits: int = 2) -> str:
        return "n/a" if v is None else f"{v:.{digits}f}"

    def delta(a: float | None, b: float | None, digits: int = 2) -> str:
        if a is None or b is None:
            return "n/a"
        d = b - a
        arrow = "↑" if d > 0 else ("↓" if d < 0 else "→")
        return f"{d:+.{digits}f} {arrow}"

    lines = [
        f"# Prompt 迭代对比:{label_a} → {label_b}",
        "",
        f"- 可比对的 clip 数:{label_a} {report_a.n_clips} / {label_b} {report_b.n_clips}",
        "",
        f"| 维度 | ρ {label_a} | ρ {label_b} | Δρ | 偏差 {label_a} | 偏差 {label_b} | Δ偏差 |",
        "|---|---|---|---|---|---|---|",
    ]
    for fa in report_a.fields:
        fb = report_b.by_name(fa.field_name)
        if fb is None:
            continue
        lines.append(
            f"| `{fa.field_name}` | {fmt(fa.spearman)} | {fmt(fb.spearman)} | "
            f"{delta(fa.spearman, fb.spearman)} | {fmt(fa.bias, 1)} | {fmt(fb.bias, 1)} | "
            f"{delta(fa.bias, fb.bias, 1)} |"
        )

    lines += [
        "",
        "## 怎么读",
        "",
        "- **Δρ 为正**:新 prompt 的排序更接近人类共识。",
        "- **Δ偏差朝 0 收**(绝对值变小)才是变好;偏差从 +15 变成 -15 不是改进,是换了个方向错。",
        "- 两轮必须用**同一份人工打分 CSV** 对比,否则差异里混着数据变化,结论作废。",
    ]
    return "\n".join(lines) + "\n"
