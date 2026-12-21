from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


class TextRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    @field_validator("question", "generated_answer", "reference_text", check_fields=False)
    @classmethod
    def meaningful_text(cls, value: str) -> str:
        if "\x00" in value:
            raise ValueError("Remove null characters.")
        if value and not any(char.isalnum() for char in value):
            raise ValueError("Include at least one letter or number.")
        return value


# ============================================================
# PS8 — Question Variation Request
# ============================================================

class VariationRequest(TextRequest):
    reference_text: str = Field(default="", max_length=2000)
    question: str = Field(..., min_length=10, max_length=4000)
    num_variations: int = Field(..., ge=1, le=20, strict=True)


class GeneratedVariationResponse(BaseModel):
    variation_id: int
    question: str
    answer_key: str
    changed_aspect: str
    learning_objective: str
    cognitive_operation: str
    difficulty: str
    similarity_score: Optional[float] = None


class VariationResponse(BaseModel):
    seed_question: str
    question_id: int
    requested_variations: int
    analysis: Dict[str, Any]
    variations: List[GeneratedVariationResponse]
    accepted_variation_count: int
    saved_variations: int
    status: str


# ============================================================
# PS2 — AI Reliability Verification
# ============================================================

class VerifyRequest(TextRequest):
    question: str = Field(..., min_length=10, max_length=4000)
    generated_answer: str = Field(..., min_length=1, max_length=16000)
    reference_text: str = Field(default="", max_length=16000)


class FlaggedSpan(BaseModel):
    text: str
    reason: str


class Contradiction(BaseModel):
    text: str
    reason: str


class UnsupportedClaim(BaseModel):
    text: str
    reason: str


class VerifyResponse(BaseModel):
    reliability_score: float
    hallucination_probability: float
    factual_consistency: float
    semantic_correctness: float
    verdict: str
    summary: str
    flagged_spans: List[FlaggedSpan]
    contradictions: List[Contradiction]
    unsupported_claims: List[UnsupportedClaim]
