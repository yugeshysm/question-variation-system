from uuid import UUID
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response
from sqlalchemy import select, text
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.exc import SQLAlchemyError

from ai.reviewer import select_reviewer
from backend.app.config import settings
from backend.app.inference_gate import lock_engine
from database.connection import get_db
from database.models import Question

router = APIRouter(prefix="/api/v1")


@router.get("/progress")
def progress(response: Response, x_job_id: UUID = Header(...)):
    response.headers["Cache-Control"] = "no-store"
    try:
        with lock_engine.begin() as conn:
            if not conn.scalar(text("SELECT to_regclass('inference_control')")):
                return {}
            return conn.scalar(text("""
                SELECT to_jsonb(c)->'progress' FROM inference_control c
                WHERE job_id=:id AND owner_pid IN (SELECT pid FROM pg_stat_activity)
            """), {"id": x_job_id}) or {}
    except SQLAlchemyError as exc:
        raise HTTPException(503, "Progress unavailable") from exc


@router.get("/reviewer")
def reviewer():
    return {"generator": settings.ollama_model,
            "reviewer": select_reviewer()}


def ordered(row):
    return sorted(row.variations, key=lambda v: (v.variation_id, v.id))


@router.get("/history")
def history(response: Response, q: str = Query("", max_length=200),
            page: int = Query(1, ge=1, le=1000000), db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    stmt = select(Question).options(selectinload(Question.variations))
    if q.strip():
        stmt = stmt.where(Question.seed_question.icontains(q.strip(), autoescape=True))
    rows = db.scalars(stmt.order_by(Question.id.desc()).offset((page - 1) * 8).limit(9)).all()
    return {"more": len(rows) > 8, "items": [
        {"question_id": row.id, "seed_question": row.seed_question,
         "created": row.created_at.isoformat() + "Z" if row.created_at else None,
         "requested": row.requested_variations,
         "variations": [{"question": v.variation_question, "answer_key": v.answer_key}
                        for v in ordered(row)]} for row in rows[:8]]}


@router.get("/history/{batch_id}/{kind}.pdf")
def download(batch_id: int, kind: Literal["questions", "answers"], db: Session = Depends(get_db)):
    from backend.app.paper import render
    row = db.get(Question, batch_id)
    if not row or not row.variations:
        raise HTTPException(404, "No questions found")
    document = render(batch_id, ordered(row), kind == "answers")
    return Response(document, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="VOID-WALKER-{batch_id}-{kind}.pdf"',
        "Cache-Control": "no-store"})
