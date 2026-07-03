"""Runs the transcribe -> prosody -> evaluate chain for one Answer in the
background, so the upload request doesn't block on a slow LLM/Whisper call.

Opens its own DB session because it runs after the request-scoped session
(app.db.get_db) has already been closed.
"""

from pathlib import Path

from app.db import SessionLocal
from app.models import Answer, Evaluation
from app.services import evaluation as evaluation_service
from app.services import prosody as prosody_service
from app.services import transcription as transcription_service


def process_answer(answer_id: int) -> None:
    db = SessionLocal()
    try:
        answer = db.query(Answer).filter(Answer.id == answer_id).first()
        if not answer:
            return

        answer.status = "processing"
        db.commit()

        try:
            audio_path = Path(answer.audio_path)
            question = answer.question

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

            answer.transcript = transcript_result.text
            answer.duration_sec = prosody_result.duration_sec
            answer.words_per_minute = prosody_result.words_per_minute
            answer.filler_word_count = prosody_result.filler_word_count
            answer.filler_words = prosody_result.filler_words
            answer.pause_count = prosody_result.pause_count
            answer.pause_total_sec = prosody_result.pause_total_sec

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
                weak_sentence=eval_result.weak_sentence,
                model_name=eval_result.model_name,
            )
            answer.status = "done"
            db.commit()
        except Exception as exc:  # noqa: BLE001 - report any pipeline failure on the record
            db.rollback()
            answer.status = "failed"
            answer.error_message = str(exc)
            db.commit()
    finally:
        db.close()
