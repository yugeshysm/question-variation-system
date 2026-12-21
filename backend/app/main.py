from backend.app.cancellation import cancel_job, finalize, track_job, current
from backend.app.job_store import register
from backend.app.inference_gate import shared_inference_slot
import logging
from threading import BoundedSemaphore
from contextlib import contextmanager

import requests
from fastapi import FastAPI, Depends, HTTPException, Response
from ai.reviewer import select_reviewer
from sqlalchemy.orm import Session
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.app.config import settings
from backend.app.schemas import (
    VariationRequest,
    VariationResponse,
    VerifyRequest,
    VerifyResponse
)

from ai.question_analyzer import analyze_question
from ai.variation_generator import generate_reviewed as generate_variations
from ai.reliability_analyzer import verify_content

from database.connection import get_db
from database.crud import create_question, create_variation


logging.basicConfig(
    level=getattr(logging, settings.log_level),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)
OLLAMA_READINESS_TIMEOUT = 3
inference_slots = BoundedSemaphore(1)

@contextmanager
def model_errors():
    """Translate model failures without disclosing submitted text or raw output."""
    try:
        yield
    except TimeoutError as exc:
        raise HTTPException(504, "The model timed out. Try a smaller request.") from exc
    except ConnectionError as exc:
        raise HTTPException(503, "Cannot reach Ollama. Check System Health.") from exc
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(502, "The model returned an unusable response. Please retry.") from exc


def limit_inference():
    if not inference_slots.acquire(blocking=False):
        raise HTTPException(status_code=429, detail="Another inference request is already running.")
    try:
        with shared_inference_slot() as connection, register(connection, current.get()):
            yield
    finally:
        inference_slots.release()

# ============================================================
# FastAPI Application
# ============================================================

app = FastAPI(
    title="AI Assessment Generation & Reliability System",
    description=(
        "Integrated PS8 Question Variation Generation "
        "and PS2 AI Reliability Verification System"
    ),
    version="1.0.0"
)


# ============================================================
# Root Endpoint
# ============================================================

app.post("/api/v1/cancel")(cancel_job)


@app.get("/")
def root():
    return {
        "message": "AI Assessment Generation & Reliability System API is running"
    }


# ============================================================
# PS8 — Question Variation Generation
# ============================================================

@app.post("/generate", response_model=VariationResponse, dependencies=[Depends(track_job), Depends(limit_inference)])
def generate_question_variations(
    request: VariationRequest,
    db: Session = Depends(get_db)
):
    """
    Generate question variations using PS8.
    """
    try:
        db.execute(text("SELECT 1"))
        db.rollback()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail="Database unavailable") from exc

    # Analyze seed question
    analysis = analyze_question(request.question)

    with model_errors():
        options = {"reference_text": request.reference_text} if request.reference_text else {}
        variations = generate_variations(request.question, request.num_variations, analysis, **options)
    if len(variations) != request.num_variations:
        raise HTTPException(
            502, f"{len(variations)} of {request.num_variations} questions passed review. "
            "Nothing was saved. Try a more specific question or add trusted source material."
        )

    from ai.variation_generator import publish_progress
    publish_progress("Saving", len(variations), request.num_variations)
    # Validate the response before committing the batch.
    try:
        saved_question = create_question(
            db=db, seed_question=request.question, analysis=analysis,
            requested_variations=request.num_variations, commit=False,
        )
        question_id = saved_question.id
        for variation in variations:
            create_variation(
                db=db, question_id=question_id, variation=variation, commit=False,
            )
        count = len(variations)
        result = VariationResponse(
            seed_question=request.question,
            question_id=question_id,
            requested_variations=request.num_variations,
            analysis=analysis,
            variations=variations,
            accepted_variation_count=count,
            saved_variations=count,
            status="generated_and_saved",
        )
        finalize()
        db.commit()
        return result
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Could not save generated batch")
        raise HTTPException(status_code=503, detail="Could not save questions. Please retry.") from exc
    except Exception:
        db.rollback()
        raise


# ============================================================
# PS2 — AI Reliability Verification
# ============================================================

@app.post(
    "/api/v1/verify",
    response_model=VerifyResponse, dependencies=[Depends(track_job), Depends(limit_inference)]
)
def verify_ai_content(request: VerifyRequest, blind: bool = False, response: Response = None):
    """
    Analyze AI-generated content for reliability,
    hallucination, contradictions and unsupported claims.
    """

    with model_errors():
        reviewer = select_reviewer() if blind or settings.ollama_reviewer_model else settings.ollama_model
        if response is not None:
            response.headers["X-Reviewer"] = reviewer
            response.headers["X-Review-Mode"] = "second" if reviewer != settings.ollama_model else "same"
        result = verify_content(
            question=request.question,
            generated_answer=request.generated_answer,
            reference_text=request.reference_text,
            **({"blind": blind, "reviewer": reviewer} if blind or settings.ollama_reviewer_model else {}),
        )
        report = VerifyResponse.model_validate(result)
        finalize()
        return report


# ============================================================
# PS2 — Health Endpoint
# ============================================================

@app.get("/api/v1/health")
def health_check():
    return {
        "status": "healthy",
        "service": "PS2 AI Reliability Verification"
    }


@app.get("/api/v1/ready")
def readiness_check(db: Session = Depends(get_db)):
    dependencies = {
        "postgres": "unavailable",
        "ollama": "unavailable",
        "model": "unavailable",
    }

    try:
        db.execute(text("SELECT 1"))
        dependencies["postgres"] = "ready"
    except SQLAlchemyError:
        logger.warning("PostgreSQL readiness check failed.")

    try:
        response = requests.get(
            f"{settings.ollama_base_url}/api/tags",
            timeout=OLLAMA_READINESS_TIMEOUT,
        )
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict) or not isinstance(
            payload.get("models"), list
        ):
            raise ValueError("Invalid Ollama model-list response.")

        dependencies["ollama"] = "ready"
        model_names = {
            model.get("name")
            for model in payload["models"]
            if isinstance(model, dict) and isinstance(model.get("name"), str)
        }
        if settings.ollama_model in model_names:
            dependencies["model"] = "available"
    except (requests.RequestException, ValueError, TypeError):
        logger.warning("Ollama readiness check failed.")

    if all(value in {"ready", "available"} for value in dependencies.values()):
        return {"status": "ready", "dependencies": dependencies}

    raise HTTPException(
        status_code=503,
        detail={"status": "not_ready", "dependencies": dependencies},
    )


from backend.app.library import router as library_router
app.include_router(library_router)
