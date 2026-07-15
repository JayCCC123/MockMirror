"""Load the human interviewers' ratings (issue #3).

Expected CSV, one row per (clip, rater) — 5 raters x N clips:

    clip_id,rater_id,star_situation,star_task,star_action,star_result,structure_score,jd_match_score
    clip_001,alice,20,18,22,15,80,70
    clip_001,bob,22,16,20,18,75,65
    ...

Raters use the same rubric as the LLM (docs/rubric.md). Missing cells are an
error, not a zero — a silently-zeroed score would drag the correlation down and
look like model disagreement.
"""

import csv
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

SCORE_FIELDS = [
    "star_situation",
    "star_task",
    "star_action",
    "star_result",
    "structure_score",
    "jd_match_score",
]

_MAX = {
    "star_situation": 25,
    "star_task": 25,
    "star_action": 25,
    "star_result": 25,
    "structure_score": 100,
    "jd_match_score": 100,
}


class HumanScoreError(Exception):
    pass


@dataclass(frozen=True)
class HumanRating:
    clip_id: str
    rater_id: str
    scores: dict  # field -> int

    @property
    def star_total(self) -> int:
        return sum(self.scores[f] for f in SCORE_FIELDS[:4])


def load_human_scores(csv_path: Path) -> list[HumanRating]:
    path = Path(csv_path)
    if not path.exists():
        raise HumanScoreError(f"No human scores CSV at {path}")

    ratings: list[HumanRating] = []
    with path.open() as f:
        reader = csv.DictReader(f)
        missing_cols = {"clip_id", "rater_id", *SCORE_FIELDS} - set(reader.fieldnames or [])
        if missing_cols:
            raise HumanScoreError(f"{path}: missing columns {sorted(missing_cols)}")

        seen: set[tuple[str, str]] = set()
        for line_no, row in enumerate(reader, start=2):
            clip_id = (row.get("clip_id") or "").strip()
            rater_id = (row.get("rater_id") or "").strip()
            if not clip_id or not rater_id:
                raise HumanScoreError(f"{path}:{line_no}: clip_id and rater_id are required")

            key = (clip_id, rater_id)
            if key in seen:
                raise HumanScoreError(f"{path}:{line_no}: duplicate rating for {clip_id} by {rater_id}")
            seen.add(key)

            scores = {}
            for field in SCORE_FIELDS:
                raw = (row.get(field) or "").strip()
                if raw == "":
                    raise HumanScoreError(f"{path}:{line_no}: {field} is empty for {clip_id}/{rater_id}")
                try:
                    value = int(float(raw))
                except ValueError as exc:
                    raise HumanScoreError(f"{path}:{line_no}: {field}={raw!r} is not a number") from exc
                if not 0 <= value <= _MAX[field]:
                    raise HumanScoreError(
                        f"{path}:{line_no}: {field}={value} out of range 0-{_MAX[field]}"
                    )
                scores[field] = value
            ratings.append(HumanRating(clip_id=clip_id, rater_id=rater_id, scores=scores))

    if not ratings:
        raise HumanScoreError(f"{path} has no rating rows")
    return ratings


def mean_scores_by_clip(ratings: list[HumanRating]) -> dict[str, dict]:
    """Average the raters per clip — this consensus is what the LLM is
    correlated against."""
    grouped: dict[str, list[HumanRating]] = defaultdict(list)
    for r in ratings:
        grouped[r.clip_id].append(r)

    out: dict[str, dict] = {}
    for clip_id, rs in grouped.items():
        averaged = {f: sum(r.scores[f] for r in rs) / len(rs) for f in SCORE_FIELDS}
        averaged["star_total"] = sum(averaged[f] for f in SCORE_FIELDS[:4])
        averaged["n_raters"] = len(rs)
        out[clip_id] = averaged
    return out
