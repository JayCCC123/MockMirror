from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))


class LoginSession(Base):
    __tablename__ = "login_sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class PracticeSession(Base):
    """One mock-interview practice session for a candidate against a target job."""

    __tablename__ = "practice_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Pre-login records have no verified owner. Never infer one from their email.
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    candidate_name: Mapped[str] = mapped_column(String(120), index=True)
    candidate_email: Mapped[str] = mapped_column(String(255), default="", index=True)
    job_title: Mapped[str] = mapped_column(String(200), default="")
    jd_text: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    questions: Mapped[list["Question"]] = relationship(
        back_populates="session", cascade="all, delete-orphan", order_by="Question.order_index"
    )


class Question(Base):
    __tablename__ = "questions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("practice_sessions.id"), index=True)
    order_index: Mapped[int] = mapped_column(Integer, default=0)
    text: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(20), default="user")  # user | generated

    session: Mapped["PracticeSession"] = relationship(back_populates="questions")
    answer: Mapped["Answer | None"] = relationship(
        back_populates="question", uselist=False, cascade="all, delete-orphan"
    )


class Answer(Base):
    """One recorded/uploaded answer clip for a question, plus derived speech metrics."""

    __tablename__ = "answers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id"), unique=True, index=True)

    # pending (uploaded, queued) -> processing -> done | failed
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    error_message: Mapped[str] = mapped_column(Text, default="")

    audio_path: Mapped[str] = mapped_column(String(500))
    transcript: Mapped[str] = mapped_column(Text, default="")
    duration_sec: Mapped[float] = mapped_column(Float, default=0.0)

    words_per_minute: Mapped[float] = mapped_column(Float, default=0.0)
    filler_word_count: Mapped[int] = mapped_column(Integer, default=0)
    filler_words: Mapped[dict] = mapped_column(JSON, default=dict)  # {word: count}
    pause_count: Mapped[int] = mapped_column(Integer, default=0)
    pause_total_sec: Mapped[float] = mapped_column(Float, default=0.0)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    question: Mapped["Question"] = relationship(back_populates="answer")
    evaluation: Mapped["Evaluation | None"] = relationship(
        back_populates="answer", uselist=False, cascade="all, delete-orphan"
    )


class Evaluation(Base):
    """LLM-as-judge scoring for one answer."""

    __tablename__ = "evaluations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    answer_id: Mapped[int] = mapped_column(ForeignKey("answers.id"), unique=True, index=True)

    star_situation: Mapped[int] = mapped_column(Integer, default=0)
    star_task: Mapped[int] = mapped_column(Integer, default=0)
    star_action: Mapped[int] = mapped_column(Integer, default=0)
    star_result: Mapped[int] = mapped_column(Integer, default=0)
    star_total: Mapped[int] = mapped_column(Integer, default=0)  # 0-100

    structure_score: Mapped[int] = mapped_column(Integer, default=0)  # 0-100
    jd_match_score: Mapped[int] = mapped_column(Integer, default=0)  # 0-100

    summary: Mapped[str] = mapped_column(Text, default="")
    rewrite_suggestion: Mapped[str] = mapped_column(Text, default="")
    weak_sentence: Mapped[str] = mapped_column(Text, default="")

    model_name: Mapped[str] = mapped_column(String(80), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    answer: Mapped["Answer"] = relationship(back_populates="evaluation")
