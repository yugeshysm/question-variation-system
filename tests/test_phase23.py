import os
from types import SimpleNamespace

import pytest
import requests
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+psycopg://localhost/question_variation_test",
)

from backend.app.config import ConfigurationError, Settings, get_settings
from backend.app.main import app
from database.connection import get_db
import backend.app.main as main_module
import ai.ollama_client as ollama_module


class StubDatabase:
    def __init__(self, fails=False):
        self.fails = fails

    def execute(self, statement):
        if self.fails:
            raise SQLAlchemyError("database unavailable")
        return 1
    def rollback(self): pass
    def commit(self): pass

@pytest.fixture
def client():
    database = StubDatabase()

    def override_database():
        yield database

    app.dependency_overrides[get_db] = override_database
    with TestClient(app) as test_client:
        yield test_client, database
    app.dependency_overrides.clear()


def test_settings_defaults_environment_and_validation(monkeypatch):
    settings = Settings(
        _env_file=None,
        database_url="postgresql+psycopg://localhost/question_variation_test",
    )
    assert settings.ollama_model == "qwen2.5:7b"
    assert settings.ollama_timeout == 600
    assert settings.ollama_keep_alive == "5m"

    monkeypatch.setenv("OLLAMA_BASE_URL", "http://ollama.local:11434/")
    monkeypatch.setenv("OLLAMA_MODEL", "qwen2.5:test")
    monkeypatch.setenv("OLLAMA_TIMEOUT", "90")
    monkeypatch.setenv("OLLAMA_KEEP_ALIVE", "10m")
    monkeypatch.setenv("APP_ENV", "TEST")
    monkeypatch.setenv("LOG_LEVEL", "debug")
    env_settings = Settings(
        _env_file=None,
        database_url="postgresql+psycopg://localhost/question_variation_test",
    )
    assert env_settings.ollama_base_url == "http://ollama.local:11434"
    assert env_settings.ollama_model == "qwen2.5:test"
    assert env_settings.ollama_timeout == 90
    assert env_settings.ollama_keep_alive == "10m"
    assert env_settings.app_env == "test"
    assert env_settings.log_level == "DEBUG"

    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            database_url="sqlite:///not-supported.db",
        )
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            database_url="postgresql+psycopg://localhost/test",
            ollama_timeout=0,
        )


def test_configuration_errors_do_not_echo_invalid_values(monkeypatch):
    marker = "private-config-marker"
    monkeypatch.setenv("DATABASE_URL", marker)
    get_settings.cache_clear()
    try:
        with pytest.raises(ConfigurationError) as error:
            get_settings()
    finally:
        get_settings.cache_clear()
    assert marker not in str(error.value)


def test_existing_root_and_health_contracts(client):
    test_client, _ = client
    assert test_client.get("/").json() == {
        "message": "AI Assessment Generation & Reliability System API is running"
    }
    assert test_client.get("/api/v1/health").json() == {
        "status": "healthy",
        "service": "PS2 AI Reliability Verification",
    }


def test_existing_generation_contract_is_preserved(client, monkeypatch):
    test_client, _ = client
    monkeypatch.setattr(main_module, "analyze_question", lambda question: {
        "topic": "General",
        "question_type": "Explanation",
        "difficulty": "Easy",
        "key_concepts": [],
    })
    monkeypatch.setattr(
        main_module,
        "generate_variations",
        lambda question, count, analysis: [
            {
                "variation_id": 1,
                "question": "Explain a related scenario.",
                "answer_key": "A concise, relevant explanation.",
                "changed_aspect": "Scenario",
                "learning_objective": "Explain the same concept.",
                "cognitive_operation": "Explanation",
                "difficulty": "Easy",
            }
        ],
    )
    monkeypatch.setattr(
        main_module,
        "create_question",
        lambda **kwargs: SimpleNamespace(id=27),
    )
    monkeypatch.setattr(
        main_module,
        "create_variation",
        lambda **kwargs: SimpleNamespace(id=1),
    )

    response = test_client.post(
        "/generate",
        json={"question": "Explain how a CPU cache operates.", "num_variations": 1},
    )
    assert response.status_code == 200
    assert set(response.json()) == {
        "seed_question",
        "question_id",
        "requested_variations",
        "analysis",
        "variations",
        "accepted_variation_count",
        "saved_variations",
        "status",
    }


def test_existing_verify_contract_is_preserved(client, monkeypatch):
    test_client, _ = client
    result = {
        "reliability_score": 90,
        "hallucination_probability": 0.1,
        "factual_consistency": 0.9,
        "semantic_correctness": 0.9,
        "verdict": "trustworthy",
        "summary": "Supported.",
        "flagged_spans": [],
        "contradictions": [],
        "unsupported_claims": [],
    }
    monkeypatch.setattr(main_module, "verify_content", lambda **kwargs: result)

    response = test_client.post(
        "/api/v1/verify",
        json={"question": "What does this system do?", "generated_answer": "It assesses content."},
    )
    assert response.status_code == 200
    assert response.json() == result


def test_readiness_checks_postgres_ollama_and_model(client, monkeypatch):
    test_client, database = client
    requests_seen = []

    class OllamaResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {"models": [{"name": "qwen2.5:7b"}]}

    def fake_get(url, timeout):
        requests_seen.append((url, timeout))
        return OllamaResponse()

    monkeypatch.setattr(main_module.requests, "get", fake_get)

    response = test_client.get("/api/v1/ready")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "dependencies": {
            "postgres": "ready",
            "ollama": "ready",
            "model": "available",
        },
    }
    assert requests_seen[0][1] <= 5
    assert not database.fails


def test_readiness_returns_503_without_model_or_database(client, monkeypatch):
    test_client, database = client
    database.fails = True

    class OllamaResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {"models": [{"name": "other-model"}]}

    monkeypatch.setattr(
        main_module.requests,
        "get",
        lambda url, timeout: OllamaResponse(),
    )
    monkeypatch.setattr(
        main_module.requests,
        "post",
        lambda *args, **kwargs: pytest.fail("readiness must not generate text"),
    )

    response = test_client.get("/api/v1/ready")
    assert response.status_code == 503
    assert response.json()["detail"]["status"] == "not_ready"
    assert "database unavailable" not in response.text


def test_readiness_returns_503_when_ollama_is_unreachable(client, monkeypatch):
    test_client, _ = client

    def fail_request(*args, **kwargs):
        raise requests.Timeout("private endpoint details")

    monkeypatch.setattr(main_module.requests, "get", fail_request)
    response = test_client.get("/api/v1/ready")
    assert response.status_code == 503
    assert response.json()["detail"]["dependencies"]["ollama"] == "unavailable"
    assert "private endpoint details" not in response.text


def test_ollama_client_uses_configuration_without_logging_content(
    monkeypatch, caplog
):
    calls = {}
    prompt = "private prompt content"
    generated_text = "private generated content"

    class OllamaResponse:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return {"response": generated_text}

    def fake_post(url, json, timeout):
        calls.update(url=url, payload=json, timeout=timeout)
        return OllamaResponse()

    monkeypatch.setattr(ollama_module.requests, "post", fake_post)
    caplog.set_level("INFO")

    assert ollama_module.ask_ollama(prompt) == generated_text
    assert calls["url"].endswith("/api/generate")
    assert calls["payload"]["model"] == "qwen2.5:7b"
    assert calls["payload"]["keep_alive"] == "5m"
    assert calls["payload"]["prompt"] == prompt
    assert calls["timeout"] == 600
    assert prompt not in caplog.text
    assert generated_text not in caplog.text


@pytest.mark.parametrize(
    ("request_error", "message"),
    [
        (requests.Timeout, "Ollama request timed out."),
        (requests.ConnectionError, "Could not connect to the Ollama service."),
    ],
)
def test_ollama_client_surfaces_safe_connection_errors(
    monkeypatch, request_error, message
):
    def fail_request(*args, **kwargs):
        raise request_error("private endpoint details")

    monkeypatch.setattr(ollama_module.requests, "post", fail_request)
    with pytest.raises((TimeoutError, ConnectionError), match=message):
        ollama_module.ask_ollama("private prompt content")
