"""Run the configured LLM judge over a calibration dataset (issues #2/#3).

Transcribes each clip (unless the manifest already carries a transcript), scores
it with the same evaluation.evaluate() the product uses — same rubric, same
prompt — and returns clip_id -> scores ready for agreement.compute_agreement().

Scoring the calibration set through the *product* code path (rather than a
bespoke prompt) is the point: otherwise the correlation you report isn't the
correlation your users get.
"""

from dataclasses import asdict, dataclass
from pathlib import Path

from app.calibration.dataset import ClipSpec
from app.services import evaluation as evaluation_service
from app.services import transcription as transcription_service


@dataclass
class ClipScore:
    clip_id: str
    star_situation: int
    star_task: int
    star_action: int
    star_result: int
    star_total: int
    structure_score: int
    jd_match_score: int
    transcript: str
    model_name: str


def score_clip(clip: ClipSpec, dataset_dir: Path) -> ClipScore:
    transcript = clip.transcript
    if not transcript:
        transcript = transcription_service.transcribe(clip.audio_path(dataset_dir)).text

    result = evaluation_service.evaluate(
        question=clip.question,
        transcript=transcript,
        job_title=clip.job_title,
        jd_text=clip.jd_text,
    )
    return ClipScore(
        clip_id=clip.clip_id,
        star_situation=result.star_situation,
        star_task=result.star_task,
        star_action=result.star_action,
        star_result=result.star_result,
        star_total=result.star_total,
        structure_score=result.structure_score,
        jd_match_score=result.jd_match_score,
        transcript=transcript,
        model_name=result.model_name,
    )


def run_llm_scoring(
    clips: list[ClipSpec],
    dataset_dir: Path,
    progress=None,
) -> tuple[dict[str, dict], list[ClipScore]]:
    """Returns (clip_id -> score dict for agreement math, raw ClipScore list)."""
    scores: dict[str, dict] = {}
    raw: list[ClipScore] = []

    for i, clip in enumerate(clips, start=1):
        if progress:
            progress(i, len(clips), clip.clip_id)
        clip_score = score_clip(clip, dataset_dir)
        raw.append(clip_score)
        scores[clip.clip_id] = {
            k: v
            for k, v in asdict(clip_score).items()
            if k not in {"clip_id", "transcript", "model_name"}
        }
    return scores, raw
