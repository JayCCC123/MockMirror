"""Calibration dataset: the shared spine for issues #2 (build the dataset) and
#3 (LLM-vs-human agreement).

A dataset is a directory containing:
    manifest.json        — one entry per answer clip (see ClipSpec)
    audio/<file>         — the recordings referenced by the manifest
    human_scores.csv     — filled in by the human raters (see human_scores.py)

The manifest is hand-authored (or produced while collecting recordings); this
module only reads and validates it, so a bad row fails loudly at load time
instead of silently skewing a correlation number later.
"""

import json
from dataclasses import dataclass
from pathlib import Path

# Quality tiers we deliberately want represented, so the calibration set has
# enough spread to produce a meaningful correlation (see docs/calibration.md).
VALID_TIERS = {"strong", "medium", "weak"}


@dataclass(frozen=True)
class ClipSpec:
    """One answer recording + the context needed to score it."""

    clip_id: str
    audio_file: str
    question: str
    job_title: str = ""
    jd_text: str = ""
    role_family: str = ""  # e.g. backend / pm / data — for coverage checks
    expected_tier: str = ""  # strong | medium | weak
    transcript: str = ""  # optional: skip ASR and score this text directly

    def audio_path(self, dataset_dir: Path) -> Path:
        return dataset_dir / "audio" / self.audio_file


class DatasetError(Exception):
    pass


def _require(entry: dict, key: str, index: int) -> str:
    value = entry.get(key)
    if not value or not str(value).strip():
        raise DatasetError(f"manifest entry #{index} is missing required field {key!r}")
    return str(value).strip()


def load_manifest(dataset_dir: Path) -> list[ClipSpec]:
    manifest_path = Path(dataset_dir) / "manifest.json"
    if not manifest_path.exists():
        raise DatasetError(f"No manifest.json in {dataset_dir}")

    raw = json.loads(manifest_path.read_text())
    entries = raw.get("clips") if isinstance(raw, dict) else raw
    if not isinstance(entries, list):
        raise DatasetError("manifest.json must be a list of clips, or {\"clips\": [...]}")

    clips: list[ClipSpec] = []
    seen: set[str] = set()
    for i, entry in enumerate(entries):
        clip_id = _require(entry, "clip_id", i)
        if clip_id in seen:
            raise DatasetError(f"duplicate clip_id {clip_id!r} in manifest")
        seen.add(clip_id)

        tier = str(entry.get("expected_tier", "")).strip()
        if tier and tier not in VALID_TIERS:
            raise DatasetError(
                f"clip {clip_id!r}: expected_tier {tier!r} must be one of {sorted(VALID_TIERS)}"
            )

        transcript = str(entry.get("transcript", "")).strip()
        # Either we can hear it or we were handed the text — otherwise there is
        # nothing to score.
        audio_file = str(entry.get("audio_file", "")).strip()
        if not audio_file and not transcript:
            raise DatasetError(f"clip {clip_id!r}: needs an audio_file or a transcript")

        clips.append(
            ClipSpec(
                clip_id=clip_id,
                audio_file=audio_file,
                question=_require(entry, "question", i),
                job_title=str(entry.get("job_title", "")).strip(),
                jd_text=str(entry.get("jd_text", "")).strip(),
                role_family=str(entry.get("role_family", "")).strip(),
                expected_tier=tier,
                transcript=transcript,
            )
        )

    if not clips:
        raise DatasetError("manifest.json contains no clips")
    return clips


def coverage_report(clips: list[ClipSpec]) -> dict:
    """Does the dataset actually span roles and quality tiers? #2 asks for
    20-30 clips across >=3 role families with strong/medium/weak all present —
    this makes that checkable instead of assumed."""
    by_tier: dict[str, int] = {}
    by_role: dict[str, int] = {}
    for c in clips:
        by_tier[c.expected_tier or "(unlabelled)"] = by_tier.get(c.expected_tier or "(unlabelled)", 0) + 1
        by_role[c.role_family or "(unlabelled)"] = by_role.get(c.role_family or "(unlabelled)", 0) + 1

    missing_tiers = sorted(VALID_TIERS - {c.expected_tier for c in clips})
    return {
        "total_clips": len(clips),
        "by_tier": by_tier,
        "by_role_family": by_role,
        "missing_tiers": missing_tiers,
        "meets_target": len(clips) >= 20 and not missing_tiers and len(by_role) >= 3,
    }
