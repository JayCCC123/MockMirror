from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session as DBSession, joinedload

from app.db import get_db
from app.models import Answer, PracticeSession, Question, User
from app.routers.auth import current_user
from app.schemas import DashboardOut, DashboardPoint

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardOut)
def get_dashboard(
    candidate_email: str | None = None,
    candidate_name: str | None = None,
    user: User = Depends(current_user),
    db: DBSession = Depends(get_db),
):
    query = db.query(PracticeSession).filter_by(owner_id=user.id).options(
        joinedload(PracticeSession.questions).joinedload(Question.answer).joinedload(Answer.evaluation)
    )
    if candidate_email:
        query = query.filter(PracticeSession.candidate_email == candidate_email)
    elif candidate_name:
        query = query.filter(PracticeSession.candidate_name == candidate_name)
    sessions = query.order_by(PracticeSession.created_at.asc()).all()

    if not sessions:
        if not candidate_email and not candidate_name:
            return DashboardOut(candidate_name="", points=[])
        raise HTTPException(status_code=404, detail="No sessions found for this candidate")

    points: list[DashboardPoint] = []
    for s in sessions:
        answers = [q.answer for q in s.questions if q.answer and q.answer.evaluation]
        if not answers:
            continue

        n = len(answers)
        avg_star = sum(a.evaluation.star_total for a in answers) / n
        avg_structure = sum(a.evaluation.structure_score for a in answers) / n
        avg_jd_match = sum(a.evaluation.jd_match_score for a in answers) / n
        avg_wpm = sum(a.words_per_minute for a in answers) / n
        avg_pause = sum(a.pause_total_sec for a in answers) / n

        word_counts = [max(a.words_per_minute * a.duration_sec / 60, 1) for a in answers]
        filler_rate = sum(
            (a.filler_word_count / wc) * 100 for a, wc in zip(answers, word_counts)
        ) / n

        points.append(
            DashboardPoint(
                session_id=s.id,
                created_at=s.created_at,
                avg_star_total=round(avg_star, 1),
                avg_structure_score=round(avg_structure, 1),
                avg_jd_match_score=round(avg_jd_match, 1),
                avg_words_per_minute=round(avg_wpm, 1),
                avg_filler_rate=round(filler_rate, 1),
                avg_pause_total_sec=round(avg_pause, 1),
            )
        )

    return DashboardOut(candidate_name=sessions[0].candidate_name, points=points)
