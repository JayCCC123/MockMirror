from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session as DBSession, joinedload

from app.db import get_db
from app.models import Answer, PracticeSession, Question, User
from app.routers.auth import current_user
from app.schemas import SessionCreate, SessionOut, SessionSummaryOut
from app.services.question_gen import generate_questions

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.post("", response_model=SessionOut, status_code=201)
def create_session(payload: SessionCreate, user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    questions = payload.questions or generate_questions(payload.job_title, payload.jd_text)

    session = PracticeSession(
        owner_id=user.id,
        candidate_name=payload.candidate_name,
        candidate_email=user.email,
        job_title=payload.job_title,
        jd_text=payload.jd_text,
    )
    session.questions = [
        Question(
            order_index=i,
            text=q,
            source="user" if payload.questions else "generated",
        )
        for i, q in enumerate(questions)
    ]
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


@router.get("", response_model=list[SessionSummaryOut])
def list_sessions(
    candidate_email: str | None = None,
    candidate_name: str | None = None,
    user: User = Depends(current_user),
    db: DBSession = Depends(get_db),
):
    """Optional filters can only narrow the signed-in user's own results."""
    query = db.query(PracticeSession).filter_by(owner_id=user.id).options(
        joinedload(PracticeSession.questions).joinedload(Question.answer).joinedload(Answer.evaluation)
    )
    if candidate_email:
        query = query.filter(PracticeSession.candidate_email == candidate_email)
    elif candidate_name:
        query = query.filter(PracticeSession.candidate_name == candidate_name)
    sessions = query.order_by(PracticeSession.created_at.desc()).all()

    summaries = []
    for s in sessions:
        answered = [q.answer for q in s.questions if q.answer is not None]
        star_scores = [a.evaluation.star_total for a in answered if a.evaluation]
        summaries.append(
            SessionSummaryOut(
                id=s.id,
                candidate_name=s.candidate_name,
                candidate_email=s.candidate_email,
                job_title=s.job_title,
                created_at=s.created_at,
                question_count=len(s.questions),
                answered_count=len(answered),
                avg_star_total=(sum(star_scores) / len(star_scores)) if star_scores else None,
            )
        )
    return summaries


@router.get("/{session_id}", response_model=SessionOut)
def get_session(session_id: int, user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    session = (
        db.query(PracticeSession)
        .options(joinedload(PracticeSession.questions).joinedload(Question.answer).joinedload(Answer.evaluation))
        .filter_by(id=session_id, owner_id=user.id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session
