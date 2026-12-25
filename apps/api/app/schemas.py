from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, SecretStr


class Credentials(BaseModel):
    email: EmailStr
    password: SecretStr


class Account(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    email: str


class SessionCreate(BaseModel):
    candidate_name: str
    job_title: str = ""
    jd_text: str = ""
    questions: list[str] = []  # if empty, backend generates questions from job_title/jd_text


class QuestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_index: int
    text: str
    source: str


class EvaluationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    star_situation: int
    star_task: int
    star_action: int
    star_result: int
    star_total: int
    structure_score: int
    jd_match_score: int
    summary: str
    rewrite_suggestion: str
    weak_sentence: str
    model_name: str


class AnswerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: str
    error_message: str
    transcript: str
    duration_sec: float
    words_per_minute: float
    filler_word_count: int
    filler_words: dict
    pause_count: int
    pause_total_sec: float
    created_at: datetime
    evaluation: EvaluationOut | None = None


class QuestionWithAnswerOut(QuestionOut):
    answer: AnswerOut | None = None


class SessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    candidate_name: str
    candidate_email: str
    job_title: str
    jd_text: str
    created_at: datetime
    questions: list[QuestionWithAnswerOut] = []


class SessionSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    candidate_name: str
    candidate_email: str
    job_title: str
    created_at: datetime
    question_count: int
    answered_count: int
    avg_star_total: float | None = None


class DashboardPoint(BaseModel):
    session_id: int
    created_at: datetime
    avg_star_total: float
    avg_structure_score: float
    avg_jd_match_score: float
    avg_words_per_minute: float
    avg_filler_rate: float  # fillers per 100 words
    avg_pause_total_sec: float


class DashboardOut(BaseModel):
    candidate_name: str
    points: list[DashboardPoint]
