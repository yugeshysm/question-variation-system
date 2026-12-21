import json
import os
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+psycopg://localhost/question_variation_test",
)

from ai import variation_generator
import ai.ollama_client as ollama_module
from backend.app.main import app
import backend.app.main as main_module
from database.connection import get_db
from database.crud import create_variation
from database.models import Variation


ANALYSIS = {
    "topic": "Computer Architecture",
    "question_type": "Explanation",
    "difficulty": "Medium",
    "key_concepts": [],
}
SEED_QUESTION = (
    "Explain how CPU cache memory improves access time for a processor."
)
VALID_VARIATION = {
    "variation_id": 1,
    "question": (
        "Explain how a CPU cache helps process telemetry data in a spacecraft."
    ),
    "answer_key": (
        "A CPU cache stores recently or frequently used instructions and data "
        "near the processor. This reduces average memory-access latency when "
        "processing telemetry."
    ),
    "changed_aspect": "Spacecraft telemetry processing context",
    "learning_objective": (
        "Explanation: Explain how CPU cache memory improves access time for a processor."
    ),
    "cognitive_operation": "Explanation",
    "difficulty": "Medium",
}


@pytest.fixture
def client(monkeypatch):
    def override_database():
        yield SimpleNamespace(execute=lambda statement: None, rollback=lambda: None, commit=lambda: None)

    from contextlib import nullcontext
    monkeypatch.setattr(main_module, "shared_inference_slot", nullcontext)
    app.dependency_overrides[get_db] = override_database
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_valid_answer_key_generation_uses_one_json_mode_request(monkeypatch):
    calls = []

    def fake_ask_ollama(prompt, json_mode=False):
        calls.append((prompt, json_mode))
        return json.dumps({"variations": [VALID_VARIATION]})

    monkeypatch.setattr(variation_generator, "ask_ollama", fake_ask_ollama)
    monkeypatch.setattr(
        variation_generator, "calculate_similarity", lambda *_: 0.12
    )

    variations = variation_generator.generate_variations(
        SEED_QUESTION, 1, ANALYSIS
    )

    assert len(variations) == 1
    assert variations[0]["answer_key"] == VALID_VARIATION["answer_key"]
    assert len(calls) == 1
    assert calls[0][1] is True
    assert '"answer_key"' in calls[0][0]


def test_missing_answer_key_is_rejected(monkeypatch):
    variation = {**VALID_VARIATION}
    variation.pop("answer_key")

    assert variation_generator.validate_candidates(
        SEED_QUESTION, [variation], ANALYSIS, []
    ) == []


def test_missing_question_is_rejected():
    variation = {**VALID_VARIATION}
    variation.pop("question")

    assert variation_generator.is_valid_variation(variation, ANALYSIS) is False


def test_empty_answer_key_is_rejected():
    variation = {**VALID_VARIATION, "answer_key": "  "}

    assert variation_generator.is_valid_variation(variation, ANALYSIS) is False


def test_invalid_answer_key_type_is_rejected():
    variation = {**VALID_VARIATION, "answer_key": ["not", "text"]}

    assert variation_generator.is_valid_variation(variation, ANALYSIS) is False


def test_answer_key_that_repeats_question_is_rejected():
    question = "Explain how cache memory works?"
    variation = {
        **VALID_VARIATION,
        "question": question,
        "answer_key": "Explain how cache memory works",
    }

    assert variation_generator.is_valid_variation(variation, ANALYSIS) is False


def test_malformed_json_is_retried_without_fabricating_answers(monkeypatch):
    calls = []
    monkeypatch.setattr(
        variation_generator,
        "ask_ollama",
        lambda prompt, json_mode=False: calls.append(prompt) or "{not json",
    )

    assert variation_generator.generate_variations(
        SEED_QUESTION, 1, ANALYSIS
    ) == []
    assert len(calls) == variation_generator.MAX_REGENERATION_ATTEMPTS


def test_existing_duplicate_validation_is_preserved(monkeypatch):
    monkeypatch.setattr(
        variation_generator, "calculate_similarity", lambda *_: 0.75
    )

    assert variation_generator.validate_candidates(
        SEED_QUESTION,
        [VALID_VARIATION],
        ANALYSIS,
        ["A previously accepted question about a CPU cache."],
    ) == []


class FakeSession:
    def __init__(self):
        self.added = []

    def add(self, instance):
        self.added.append(instance)

    def commit(self):
        pass

    def refresh(self, instance):
        instance.id = 41


def test_answer_key_is_persisted_by_crud():
    db = FakeSession()

    saved = create_variation(
        db=db,
        question_id=7,
        variation=VALID_VARIATION,
    )

    assert saved.answer_key == VALID_VARIATION["answer_key"]
    assert db.added == [saved]


def test_api_keeps_existing_fields_and_returns_answer_key(client, monkeypatch):
    monkeypatch.setattr(main_module, "analyze_question", lambda question: ANALYSIS)
    monkeypatch.setattr(
        main_module,
        "generate_variations",
        lambda question, count, analysis: [{**VALID_VARIATION}],
    )
    monkeypatch.setattr(
        main_module, "create_question", lambda **kwargs: SimpleNamespace(id=27)
    )
    monkeypatch.setattr(
        main_module, "create_variation", lambda **kwargs: SimpleNamespace(id=41)
    )

    response = client.post(
        "/generate",
        json={"question": SEED_QUESTION, "num_variations": 1},
    )

    assert response.status_code == 200
    body = response.json()
    assert {
        "seed_question",
        "question_id",
        "requested_variations",
        "analysis",
        "variations",
        "saved_variations",
        "status",
    }.issubset(body)
    assert body["variations"][0]["answer_key"] == VALID_VARIATION["answer_key"]
    assert body["accepted_variation_count"] == 1
    assert body["saved_variations"] == 1
    assert body["status"] == "generated_and_saved"


def test_api_rejects_partial_generation_before_saving(client, monkeypatch):
    monkeypatch.setattr(main_module, "analyze_question", lambda question: ANALYSIS)
    monkeypatch.setattr(
        main_module,
        "generate_variations",
        lambda question, count, analysis: [{**VALID_VARIATION}],
    )
    monkeypatch.setattr(main_module, "create_question",
                        lambda **kwargs: pytest.fail("incomplete set reached storage"))

    response = client.post(
        "/generate",
        json={"question": SEED_QUESTION, "num_variations": 2},
    )

    assert response.status_code == 502
    assert "1 of 2" in response.json()["detail"]
    assert "Nothing was saved" in response.json()["detail"]


def test_historical_variation_can_have_null_answer_key():
    historical_data = {
        "variation_id": 1,
        "question": "A historical question without an answer key.",
    }

    saved = create_variation(
        db=FakeSession(),
        question_id=7,
        variation=historical_data,
    )

    assert saved.answer_key is None


def test_ollama_json_mode_is_opt_in(monkeypatch):
    payloads = []

    class OllamaResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {"response": "{}"}

    def fake_post(url, json, timeout):
        payloads.append(json)
        return OllamaResponse()

    monkeypatch.setattr(ollama_module.requests, "post", fake_post)
    ollama_module.ask_ollama("generation prompt", json_mode=True)
    ollama_module.ask_ollama("verification prompt")

    assert payloads[0]["format"] == "json"
    assert "format" not in payloads[1]
def test_generate_fails_fast_when_database_unavailable(client, monkeypatch):
    from sqlalchemy.exc import SQLAlchemyError
    def fail_execute(statement):
        raise SQLAlchemyError("offline")
    rollbacks = []
    db = SimpleNamespace(execute=fail_execute, rollback=lambda: rollbacks.append(True))
    app.dependency_overrides[get_db] = lambda: db
    monkeypatch.setattr(main_module, "analyze_question", lambda question: pytest.fail("unexpected inference"))
    response = client.post("/generate", json={"question": SEED_QUESTION, "num_variations": 1})
    assert response.status_code == 503 and response.json()["detail"] == "Database unavailable" and rollbacks == [True]

@pytest.mark.parametrize("path", ["/generate", "/api/v1/verify"])
def test_busy_inference_returns_429(client, path):
    assert main_module.inference_slots.acquire(blocking=False)
    try:
        assert client.post(path, json={}).status_code == 429
    finally:
        main_module.inference_slots.release()
