import asyncio
import json
from contextlib import nullcontext
from threading import Event, Thread
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from ai import answer_review, reliability_analyzer, variation_generator
from ai.quantitative import valid_energy
from backend.app import cancellation, main
from database.connection import get_db


@pytest.mark.parametrize("path", ["/generate", "/api/v1/verify"])
def test_cancel_closes_model_transport_and_releases_slot(monkeypatch, path):
    monkeypatch.setattr(cancellation, "request_stop", lambda _: False)
    entered, closed = Event(), Event()

    async def stall(*args, **kwargs):
        entered.set()
        try:
            await asyncio.sleep(5)
        finally:
            closed.set()

    db = Mock()
    monkeypatch.setattr(main, "shared_inference_slot", nullcontext)
    monkeypatch.setitem(main.app.dependency_overrides, get_db, lambda: db)
    monkeypatch.setattr(cancellation.httpx.AsyncClient, "post", stall)
    headers = {"X-Job-ID": str(uuid4())}
    body = {"question": "Describe how caches work.", "num_variations": 1, "generated_answer": "Fast."}
    results = []
    with TestClient(main.app) as client:
        t = Thread(target=lambda: results.append(client.post(path, json=body, headers=headers)))
        t.start()
        assert entered.wait(3)
        assert client.post("/api/v1/cancel", headers={"X-Job-ID": str(uuid4())}).status_code == 404
        assert client.post("/api/v1/cancel", headers=headers).status_code == 200
        t.join(3)
        assert closed.is_set() and results[0].status_code == 409
        assert client.post("/api/v1/cancel", headers=headers).status_code == 404
    assert not cancellation.active
    assert main.inference_slots.acquire(blocking=False)
    main.inference_slots.release()
    db.add.assert_not_called()
    db.commit.assert_not_called()


def test_disconnect_and_commit_boundary():
    async def run():
        request = Mock(is_disconnected=AsyncMock(return_value=True))
        with pytest.raises(HTTPException) as err:
            await cancellation.Job(request).checkpoint(True)
        assert err.value.status_code == 409
        request.is_disconnected.return_value = False
        job = cancellation.Job(request)
        await job.checkpoint(True)
        key = uuid4()
        cancellation.active[key] = job
        try:
            with pytest.raises(HTTPException) as err:
                await cancellation.cancel_job(key)
            assert err.value.status_code == 409
            assert not job.cancelled.is_set()
        finally:
            del cancellation.active[key]
    asyncio.run(run())


@pytest.mark.parametrize("response", ["{}", "null", "not json", '{"checks":[]}',
    '{"checks":[{"id":2,"check":"ok","correct":true}]}',
    '{"checks":[{"id":1,"check":"ok","correct":"true"}]}',
    '{"checks":[{"id":1,"check":"bad","correct":false}]}'])
def test_review_fails_closed(response, monkeypatch):
    monkeypatch.setattr(answer_review, "ask_ollama", Mock(return_value=response))
    assert answer_review.review_batch("Seed", [{"question":"Question","answer_key":"Answer"}]) == []


def test_rejected_answer_is_regenerated_and_source_is_used_twice(monkeypatch):
    first, second = "Discuss how tides shape estuaries.", "Describe how waves erode cliffs."
    def draft(question):
        return json.dumps({"variations":[dict(question=question, answer_key="A mechanism.",
                                               changed_aspect="site")]})
    create = Mock(side_effect=[draft(first), draft(second)])
    review = Mock(side_effect=[json.dumps({"checks":[dict(id=1, check="assessment", correct=flag)]})
                               for flag in (False,True)])
    monkeypatch.setattr(variation_generator,"ask_ollama",create)
    monkeypatch.setattr(answer_review,"ask_ollama",review)
    result = variation_generator.generate_reviewed("Explain coastal processes.",1,{},"Course excerpt")
    assert [q["question"] for q in result] == [second]
    assert first in create.call_args_list[1].args[0]
    assert all("Course excerpt" in call.args[0] for call in create.call_args_list + review.call_args_list)


def test_empty_finding_does_not_inflate_counts(monkeypatch):
    data = dict(reliability_score=10, hallucination_probability=1, factual_consistency=0,
                semantic_correctness=0, verdict="misleading", summary="Wrong city.",
                flagged_spans=[], contradictions=[dict(text="Kyoto", reason="Tokyo is correct.")],
                unsupported_claims=[dict(text="", reason="No unsupported claims.")])
    monkeypatch.setattr(reliability_analyzer, "ask_ollama", Mock(return_value=json.dumps(data)))
    result = reliability_analyzer.verify_content("What is the capital of Japan?", "Kyoto.")
    assert len(result["contradictions"]) == 1
    assert result["unsupported_claims"] == []


@pytest.mark.parametrize("answer,correct", [
    ("0.5 * 6 * 2^2 = 12 J", True), ("0.5 * 6 * 2^2 = 24 J", False),
    ("0.5 * 6 * 2^2 = 12 W", False), ("0.5 * 4 * 3^2 = 18 J", False)])
def test_kinetic_energy(answer, correct):
    assert valid_energy("A 6 kg sled travels at 2 m/s. What is its kinetic energy?",answer) == correct
