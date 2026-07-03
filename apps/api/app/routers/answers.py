import uuid
from pathlib import Path

import soundfile as sf
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, UploadFile
from sqlalchemy.orm import Session as DBSession

from app.config import get_settings
from app.db import get_db
from app.models import Answer, Question
from app.schemas import AnswerOut
from app.services.pipeline import process_answer

router = APIRouter(prefix="/questions", tags=["answers"])
settings = get_settings()

ALLOWED_EXTENSIONS = {".webm", ".wav", ".mp3", ".m4a", ".ogg", ".mp4"}
MAX_AUDIO_BYTES = 25 * 1024 * 1024  # align with Whisper API's upload limit
MAX_DURATION_SEC = 5 * 60


@router.post("/{question_id}/answer", response_model=AnswerOut, status_code=202)
async def submit_answer(
    question_id: int,
    file: UploadFile,
    background_tasks: BackgroundTasks,
    db: DBSession = Depends(get_db),
):
    question = db.query(Question).filter(Question.id == question_id).first()
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")

    suffix = Path(file.filename or "answer.webm").suffix.lower() or ".webm"
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported audio format {suffix!r}. Allowed: {sorted(ALLOWED_EXTENSIONS)}",
        )

    contents = await file.read()
    if len(contents) > MAX_AUDIO_BYTES:
        raise HTTPException(
            status_code=400,
            detail=f"Audio file too large ({len(contents)} bytes, max {MAX_AUDIO_BYTES}).",
        )
    if len(contents) == 0:
        raise HTTPException(status_code=400, detail="Uploaded audio file is empty.")

    audio_path = settings.storage_dir / f"{uuid.uuid4().hex}{suffix}"
    audio_path.write_bytes(contents)

    try:
        info = sf.info(str(audio_path))
        duration_sec = info.frames / info.samplerate if info.samplerate else 0.0
    except Exception:
        audio_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="Could not read audio file — is it a valid audio file?")

    if duration_sec > MAX_DURATION_SEC:
        audio_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=400,
            detail=f"Audio is {duration_sec:.0f}s long, max {MAX_DURATION_SEC}s per answer.",
        )

    existing = db.query(Answer).filter(Answer.question_id == question_id).first()
    if existing:
        db.delete(existing)
        db.flush()

    answer = Answer(question_id=question_id, audio_path=str(audio_path), status="pending")
    db.add(answer)
    db.commit()
    db.refresh(answer)

    background_tasks.add_task(process_answer, answer.id)
    return answer


@router.get("/{question_id}/answer", response_model=AnswerOut)
def get_answer(question_id: int, db: DBSession = Depends(get_db)):
    """Poll this while status is pending/processing until it flips to done/failed."""
    answer = db.query(Answer).filter(Answer.question_id == question_id).first()
    if not answer:
        raise HTTPException(status_code=404, detail="No answer submitted for this question yet")
    return answer
