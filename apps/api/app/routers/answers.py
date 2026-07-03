import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlalchemy.orm import Session as DBSession

from app.config import get_settings
from app.db import get_db
from app.models import Answer, Evaluation, Question
from app.schemas import AnswerOut
from app.services import evaluation as evaluation_service
from app.services import prosody as prosody_service
from app.services import transcription as transcription_service

router = APIRouter(prefix="/questions", tags=["answers"])
settings = get_settings()


@router.post("/{question_id}/answer", response_model=AnswerOut, status_code=201)
async def submit_answer(question_id: int, file: UploadFile, db: DBSession = Depends(get_db)):
    question = db.query(Question).filter(Question.id == question_id).first()
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")

    suffix = Path(file.filename or "answer.webm").suffix or ".webm"
    audio_path = settings.storage_dir / f"{uuid.uuid4().hex}{suffix}"
    contents = await file.read()
    audio_path.write_bytes(contents)

    transcript_result = transcription_service.transcribe(audio_path)
    prosody_result = prosody_service.analyze(
        audio_path, transcript_result.text, duration_hint_sec=transcript_result.duration_sec
    )
    eval_result = evaluation_service.evaluate(
        question=question.text,
        transcript=transcript_result.text,
        job_title=question.session.job_title,
        jd_text=question.session.jd_text,
    )

    existing = db.query(Answer).filter(Answer.question_id == question_id).first()
    if existing:
        db.delete(existing)
        db.flush()

    answer = Answer(
        question_id=question_id,
        audio_path=str(audio_path),
        transcript=transcript_result.text,
        duration_sec=prosody_result.duration_sec,
        words_per_minute=prosody_result.words_per_minute,
        filler_word_count=prosody_result.filler_word_count,
        filler_words=prosody_result.filler_words,
        pause_count=prosody_result.pause_count,
        pause_total_sec=prosody_result.pause_total_sec,
    )
    answer.evaluation = Evaluation(
        star_situation=eval_result.star_situation,
        star_task=eval_result.star_task,
        star_action=eval_result.star_action,
        star_result=eval_result.star_result,
        star_total=eval_result.star_total,
        structure_score=eval_result.structure_score,
        jd_match_score=eval_result.jd_match_score,
        summary=eval_result.summary,
        rewrite_suggestion=eval_result.rewrite_suggestion,
        model_name=eval_result.model_name,
    )

    db.add(answer)
    db.commit()
    db.refresh(answer)
    return answer
