"""Generate a starter question set from a job title / JD when the candidate
doesn't supply their own questions.
"""

from app.services.llm_client import LLMNotConfigured, chat_json

SYSTEM_PROMPT = """\
You generate mock-interview question sets. Return ONLY a JSON object:
{"questions": ["...", "...", "...", "...", "..."]}

Produce exactly 5 questions with this mix — no more, no fewer of each:
1. One opening/intro question ("tell me about yourself" style).
2. Two behavioral questions that are STAR-answerable (situation/task/action/result)
   — e.g. conflict, failure, leadership, ambiguity. Vary the scenario across the two.
3. One technical or situational question grounded in the actual job title/JD content
   given below — name a real skill, tool, or responsibility mentioned in the JD
   instead of a generic "describe a technical challenge" question. If no JD/job
   title is given, ask a general problem-solving question instead.
4. One motivation/culture-fit question (why this role/company, career goals, etc).

Constraints:
- Each question must cover a genuinely different topic — no two questions should
  be answerable with the same story.
- Write in the same language as the job title/JD input (default to Chinese if the
  input is empty or already Chinese).
- No preamble, no numbering inside the strings, just the question text itself.
"""

DEFAULT_QUESTIONS = [
    "请介绍一下你自己,以及最相关的一段项目经历。",
    "说一个你遇到过的最有挑战性的技术问题,你是怎么解决的?",
    "讲一次你和团队意见不一致的经历,最后如何处理?",
    "为什么想加入我们公司/这个岗位?",
    "你如何看待自己最大的不足,以及打算如何改进?",
]


def _dedupe(questions: list[str]) -> list[str]:
    seen: set[str] = set()
    unique = []
    for q in questions:
        q = q.strip()
        key = q.lower()
        if q and key not in seen:
            seen.add(key)
            unique.append(q)
    return unique


def generate_questions(job_title: str, jd_text: str) -> list[str]:
    if not job_title and not jd_text:
        return DEFAULT_QUESTIONS

    user_prompt = f"Job title: {job_title}\nJob description:\n{jd_text}\n"
    try:
        data = chat_json(SYSTEM_PROMPT, user_prompt)
        questions = _dedupe(data.get("questions") or [])
        # If the LLM returned junk (duplicates collapsed below 5, empty
        # strings, etc.) fall back rather than shipping a thin question set.
        return questions[:5] if len(questions) >= 5 else DEFAULT_QUESTIONS
    except LLMNotConfigured:
        return DEFAULT_QUESTIONS
