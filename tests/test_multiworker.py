import asyncio
import json
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest
from fastapi import HTTPException

from ai import reliability_analyzer as verification
from ai.variation_generator import draft_schema
from backend.app import cancellation, job_store


def test_remote_cancel_dispatch(monkeypatch):
    key = uuid4()
    stop = Mock(return_value=True)
    monkeypatch.setattr(cancellation, "request_stop", stop)
    assert asyncio.run(cancellation.cancel_job(key)) == {"status": "cancelling"}
    stop.assert_called_once_with(key)


@pytest.mark.parametrize("seal", [False, True])
def test_remote_stop_prevents_commit(seal):
    job = cancellation.Job(Mock(is_disconnected=AsyncMock(return_value=False)), uuid4())
    job.registration = Mock()
    job.registration.check.return_value = True
    with pytest.raises(HTTPException) as error:
        asyncio.run(job.checkpoint(seal))
    assert error.value.status_code == 409
    assert not job.sealed
    job.registration.check.assert_called_once_with(seal)


def test_slot_cleanup_on_exception():
    from unittest.mock import MagicMock
    conn = MagicMock()
    job = cancellation.Job(None, uuid4())
    with pytest.raises(RuntimeError):
        with job_store.register(conn, job):
            assert job.registration is not None
            raise RuntimeError()
    assert job.registration is None
    statement, params = conn.execute.call_args.args
    assert "DELETE FROM inference_control" in str(statement)
    assert params["id"] == job.job_id


@pytest.mark.parametrize("count", [1, 3, 5])
def test_draft_size_and_required_fields(count):
    items = draft_schema(count)["properties"]["variations"]
    assert items["maxItems"] == items["minItems"] == count
    assert set(items["items"]["required"]) == {"question", "answer_key", "changed_aspect"}


def test_malformed_verification_retries_once(monkeypatch):
    data = dict(reliability_score=100, factual_consistency=1, semantic_correctness=1,
                hallucination_probability=0, verdict="trustworthy", summary="Matches reference.",
                contradictions=[], flagged_spans=[], unsupported_claims=[])
    ask = Mock(side_effect=[json.dumps(dict(data,summary="")), json.dumps(data)])
    monkeypatch.setattr(verification, "ask_ollama", ask)
    assert verification.verify_content("Capital of Japan?", "Tokyo.", "Tokyo.") == data
    assert ask.call_count == 2


def test_reference_is_not_misquoted_as_short_answer():
    data = dict(reliability_score=0, factual_consistency=0, semantic_correctness=0,
                hallucination_probability=1, verdict="misleading", summary="Incorrect city.",
                contradictions=[{"text":"Tokyo.","reason":"The answer conflicts with the reference."}],
                flagged_spans=[], unsupported_claims=[])
    result = verification.validate_report(json.dumps(data), "Kyoto.", "Tokyo.")
    assert result["contradictions"][0]["text"] == "Kyoto."



def test_spare_draft_keeps_review_and_caps_results(monkeypatch):
    from ai import variation_generator as gen
    candidates = [dict(question=f"Question about scenario {i}?", answer_key="Example answer.",
                       changed_aspect="context") for i in range(4)]
    draft = Mock(return_value=json.dumps({"variations": candidates}))
    review = Mock(side_effect=lambda seed, batch, source: batch[1:])
    monkeypatch.setattr(gen, "ask_ollama", draft)
    monkeypatch.setattr(gen, "calculate_similarity", lambda *_: 0.2)
    monkeypatch.setattr(gen, "review_batch", review)
    result = gen.generate_reviewed("What is a scenario?", 3, {})
    assert draft.call_count == review.call_count == 1
    assert draft.call_args.kwargs["json_mode"]["properties"]["variations"]["minItems"] == 4
    assert [item["question"] for item in result] == [item["question"] for item in candidates[1:]]
    assert [item["variation_id"] for item in result] == [1, 2, 3]
