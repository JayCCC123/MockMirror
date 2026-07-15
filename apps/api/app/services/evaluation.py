"""LLM-as-judge: score one Q&A against the STAR framework, structure clarity,
and JD fit, plus a concrete rewrite suggestion. This is the core
differentiator of MockMirror — see W3-4 milestone (rubric + human-rater
calibration) in the project brief.
"""

from dataclasses import dataclass, field

from app.config import get_settings
from app.services.llm_client import LLMNotConfigured, chat_json

settings = get_settings()

# Mirrors docs/rubric.md — the same rubric human raters use during calibration.
# Keep the two in sync: editing one without the other invalidates the
# LLM-vs-human correlation numbers.
SYSTEM_PROMPT = """\
You are an expert interview coach grading a candidate's spoken answer to one \
interview question. You grade ONLY the transcript text. Score strictly and \
consistently — absolute values matter less than ranking answers consistently.

## STAR (4 dimensions, 0-25 each)
Band meaning, identical for all four:
  22-25: concrete, specific, verifiable — has real anchors (names, numbers, dates)
  16-21: present but generic — the point lands, the detail doesn't
   8-15: one passing clause, or the listener must fill in the gaps
   1-7 : barely hinted at
   0   : absent, OR not applicable (see the N/A rule)

- star_situation: the backdrop — which project/team/when, what was at stake.
- star_task: the candidate's OWN responsibility/goal. "what the team had to do"
  is not the same as "what I had to do" — the latter scores higher.
- star_action: what they specifically DID and WHY they chose it. Concrete steps +
  decision rationale + "I" (not only "we") = 22-25. Listing tools without
  reasoning, or all-"we"-no-"I", caps this in the low bands.
- star_result: what happened afterwards. Quantified + impact = 22-25; real but
  unquantified ("it got much faster") = 16-21. Numbers need not be verifiable,
  but must be specific.

### N/A rule (critical)
If the question does NOT ask the candidate to recount a specific thing they did
— e.g. pure knowledge questions ("explain TCP handshake") or pure motivation
questions ("why our company") — then STAR does not apply: set ALL FOUR of
star_situation/task/action/result to 0. N/A is not the same as "answered badly";
such questions are carried by structure_score and jd_match_score. Never award
middle scores just because the dimension doesn't apply — it corrupts the
score distribution.

## structure_score (0-100)
Logical organisation of the delivery ONLY. Independent of STAR and of whether
the content is correct — a question with STAR all-0 can still score 90 here.
  85-100: clear spine; opens on point, builds in layers, lands an ending
  65-84 : spine present but with jumps or padding
  40-64 : stream of consciousness; the information is there, the order isn't
  15-39 : badly off-topic or circling; spine hard to find
  0-14  : not followable
Do NOT consider filler words, pace or pauses here (measured separately).

## jd_match_score (0-100)
How well the skills/experience shown map onto the target job.
  85-100: hits the JD's core requirements; the example is persuasive for this role
  65-84 : relevant but to peripheral requirements, or a not-quite-matching domain
  40-64 : transferable, but the interviewer has to make the leap
  15-39 : only very generic soft-skill overlap
  0-14  : unrelated
If NO job title/JD is supplied, score the answer's general value for any
technical interview using the same bands. Never default to 0 just because the
JD is missing.

## Grading discipline
- Score each dimension INDEPENDENTLY. Do not let a strong STAR pull
  structure_score up (halo effect is the top source of calibration noise).
- Do NOT penalise transcription errors. The text comes from ASR; a garbled
  technical term (e.g. "PostGur SQL" for PostgreSQL) is not the candidate's fault.

Return ONLY a JSON object with this exact shape, no markdown fences:
{
  "star_situation": <0-25 int>,
  "star_task": <0-25 int>,
  "star_action": <0-25 int>,
  "star_result": <0-25 int>,
  "structure_score": <0-100 int>,
  "jd_match_score": <0-100 int>,
  "summary": "<one or two sentences on the biggest weakness in this answer>",
  "rewrite_suggestion": "<a concretely rewritten version of the weakest 1-3 sentences, in the candidate's original language>",
  "weak_sentence": "<the exact substring from the candidate's transcript (verbatim, character-for-character) that is the weakest part — used to highlight it in the UI. Empty string if you can't quote an exact substring. Never paraphrase: a paraphrase gets discarded.>"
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
