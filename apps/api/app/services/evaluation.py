"""LLM-as-judge: score one Q&A against the STAR framework, structure clarity,
and JD fit, plus a concrete rewrite suggestion. This is the core
differentiator of MockMirror — see W3-4 milestone (rubric + human-rater
calibration) in the project brief.
"""

from dataclasses import dataclass, field

from app.config import get_settings
from app.services.llm_client import LLMNotConfigured, chat_json

settings = get_settings()

SYSTEM_PROMPT = """\
You are an expert interview coach grading a candidate's spoken answer to a \
behavioral/technical interview question. Score strictly and consistently so \
scores are comparable across candidates.

Return ONLY a JSON object with this exact shape, no markdown fences:
{
  "star_situation": <0-25 int, 0 if not applicable e.g. pure technical Q>,
  "star_task": <0-25 int>,
  "star_action": <0-25 int>,
  "star_result": <0-25 int>,
  "structure_score": <0-100 int, logical flow / clarity independent of STAR>,
  "jd_match_score": <0-100 int, how well the answer's content maps to the target job/JD>,
  "summary": "<one or two sentences on the biggest weakness in this answer>",
  "rewrite_suggestion": "<a concretely rewritten version of the weakest 1-3 sentences, in the candidate's original language>",
  "weak_sentence": "<the exact substring from the candidate's transcript (verbatim, character-for-character) that is the weakest part — used to highlight it in the UI. Empty string if you can't quote an exact substring.>"
}
"""


@dataclass
class EvaluationResult:
    star_situation: int = 0
    star_task: int = 0
    star_action: int = 0
    star_result: int = 0
    star_total: int = 0
    structure_score: int = 0
    jd_match_score: int = 0
    summary: str = ""
    rewrite_suggestion: str = ""
    weak_sentence: str = ""
    model_name: str = ""
    fields: dict = field(default_factory=dict)


def _build_user_prompt(question: str, transcript: str, job_title: str, jd_text: str) -> str:
    jd_block = f"Target job: {job_title}\nJob description:\n{jd_text}\n" if (job_title or jd_text) else ""
    return (
        f"{jd_block}\n"
        f"Interview question: {question}\n\n"
        f"Candidate's transcribed answer:\n{transcript}\n"
    )


def _model_label() -> str:
    """Which model actually produced a score, for display / auditing."""
    if settings.eval_provider == "gpt-4o":
        return "gpt-4o"
    # claude and ollama both carry their model name in eval_model.
    return settings.eval_model


def evaluate(question: str, transcript: str, job_title: str = "", jd_text: str = "") -> EvaluationResult:
    if not transcript.strip():
        return EvaluationResult(summary="No transcript available yet.", model_name="stub")

    try:
        data = chat_json(SYSTEM_PROMPT, _build_user_prompt(question, transcript, job_title, jd_text))
    except LLMNotConfigured:
        return EvaluationResult(
            summary="LLM API key not configured — evaluation skipped for now.",
            model_name="stub",
        )

    star_total = (
        data.get("star_situation", 0)
        + data.get("star_task", 0)
        + data.get("star_action", 0)
        + data.get("star_result", 0)
    )

    # The LLM sometimes paraphrases instead of quoting verbatim — only keep it
    # if it's an actual substring, so the frontend can safely highlight it.
    weak_sentence = data.get("weak_sentence", "") or ""
    if weak_sentence and weak_sentence not in transcript:
        weak_sentence = ""

    return EvaluationResult(
        star_situation=data.get("star_situation", 0),
        star_task=data.get("star_task", 0),
        star_action=data.get("star_action", 0),
        star_result=data.get("star_result", 0),
        star_total=star_total,
        structure_score=data.get("structure_score", 0),
        jd_match_score=data.get("jd_match_score", 0),
        summary=data.get("summary", ""),
        rewrite_suggestion=data.get("rewrite_suggestion", ""),
        weak_sentence=weak_sentence,
        model_name=_model_label(),
    )
