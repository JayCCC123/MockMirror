"""Generate a starter question set from a job title / JD when the candidate
doesn't supply their own questions.
"""

from app.services.llm_client import LLMNotConfigured, chat_json

SYSTEM_PROMPT = """\
You generate mock-interview questions. Return ONLY a JSON object:
{"questions": ["...", "...", ...]}
Produce 5 questions: a mix of behavioral (STAR-answerable) and role-relevant \
technical/situational questions, in the same language as the job title/JD input \
(default to Chinese if input is empty or Chinese).
"""

DEFAULT_QUESTIONS = [
    "请介绍一下你自己,以及最相关的一段项目经历。",
    "说一个你遇到过的最有挑战性的技术问题,你是怎么解决的?",
    "讲一次你和团队意见不一致的经历,最后如何处理?",
    "为什么想加入我们公司/这个岗位?",
    "你如何看待自己最大的不足,以及打算如何改进?",
]


def generate_questions(job_title: str, jd_text: str) -> list[str]:
    if not job_title and not jd_text:
        return DEFAULT_QUESTIONS

    user_prompt = f"Job title: {job_title}\nJob description:\n{jd_text}\n"
    try:
        data = chat_json(SYSTEM_PROMPT, user_prompt)
        questions = data.get("questions") or []
        return questions[:5] if questions else DEFAULT_QUESTIONS
    except LLMNotConfigured:
        return DEFAULT_QUESTIONS
