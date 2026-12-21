import json
from unittest.mock import Mock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from ai import reliability_analyzer as reliability
from ai import variation_generator as generator
from ai.question_analyzer import analyze_question
from ai.similarity_checker import calculate_similarity
from backend.app import main
from backend.app.schemas import VariationRequest, VerifyRequest


SEED = "Explain how CPU cache memory improves processor performance."


@pytest.mark.parametrize("text,operation", [
    ("Define a stack.", "Definition"),
    ("Calculate the sum of two values.", "Problem Solving"),
    ("Explain how a CPU works.", "Explanation"),
    ("What is a defined benefit plan?", "Definition"),
])
def test_operations(text, operation):
    assert analyze_question(text)["question_type"] == operation


def test_topic_boundaries():
    assert analyze_question("Describe photography.")["topic"] == "General"
    assert analyze_question("Describe memory management.")["topic"] == "Operating Systems"


@pytest.mark.parametrize("number", [True, 0, -1, 21, 1.5, "3"])
def test_invalid_counts(number):
    with pytest.raises(ValidationError):
        VariationRequest(question=SEED, num_variations=number)


@pytest.mark.parametrize("text", ["x" * 4001, "word\x00word word", "😀" * 12])
def test_invalid_seed(text):
    with pytest.raises(ValidationError):
        VariationRequest(question=text, num_variations=1)


def test_unicode_limits():
    req = VerifyRequest(question="தமிழில் விளக்குக", generated_answer="0", reference_text="a"*16000)
    assert req.generated_answer == "0"
    with pytest.raises(ValidationError):
        VerifyRequest(question=SEED, generated_answer="a"*16001)


def test_math_tokens():
    assert calculate_similarity("x + y = 3", "x + y = 3") == 1
    assert calculate_similarity("?", "!") == 0


def test_same_batch_duplicates_and_drift(monkeypatch):
    item = {"question": "Describe how cache helps a gaming console load textures.",
            "answer_key": "Cached data reduces slower accesses.", "changed_aspect": "Gaming"}
    drift = dict(item, question="Calculate the cache hit ratio from this table.")
    ask = Mock(return_value=json.dumps({"variations": [item, dict(item), drift]}))
    monkeypatch.setattr(generator, "ask_ollama", ask)
    out = generator.generate_variations(SEED, 3, analyze_question(SEED))
    assert len(out) == 1
    assert out[0]["cognitive_operation"] == "Explanation"
    assert out[0]["variation_id"] == 1


def test_twenty_variations_in_bounded_batches(monkeypatch):
    calls = []
    def ask(prompt, json_mode):
        assert json_mode and "exactly 5 " in prompt
        start = len(calls) * 5
        calls.append(prompt)
        return json.dumps({"variations": [
            {"question": f"Scenario{i} variable{i} example{i} outcome{i}?",
             "answer_key": "Solution", "changed_aspect": "scenario"}
            for i in range(start, start+5)]})
    monkeypatch.setattr(generator, "ask_ollama", ask)
    out = generator.generate_variations("Which example best fits?", 20, {})
    assert [x["variation_id"] for x in out] == list(range(1, 21))
    assert len(calls) == 4


@pytest.mark.parametrize("failure,status", [
    (TimeoutError(), 504), (ConnectionError(), 503), (ValueError(), 502), (RuntimeError(), 502)
])
def test_model_failures(monkeypatch, failure, status):
    monkeypatch.setattr(main, "verify_content", Mock(side_effect=failure))
    with pytest.raises(HTTPException) as error:
        main.verify_ai_content(VerifyRequest(question=SEED, generated_answer="Cache."))
    assert error.value.status_code == status


def test_no_empty_batch(monkeypatch):
    db = Mock()
    monkeypatch.setattr(main, "generate_variations", Mock(return_value=[]))
    with pytest.raises(HTTPException) as error:
        main.generate_question_variations(VariationRequest(question=SEED, num_variations=1), db)
    assert error.value.status_code == 502
    db.add.assert_not_called()
    db.commit.assert_not_called()


@pytest.mark.parametrize("score", [None, True, "NaN", "Infinity", -1, 101])
def test_invalid_score(monkeypatch, score):
    data = dict(reliability_score=score, hallucination_probability=0, factual_consistency=1,
                semantic_correctness=1, verdict="trustworthy", summary="OK",
                flagged_spans=[], contradictions=[], unsupported_claims=[])
    monkeypatch.setattr(reliability, "ask_ollama", Mock(return_value=json.dumps(data)))
    with pytest.raises(ValueError):
        reliability.verify_content(SEED, "Cache.")




@pytest.mark.parametrize("question,answer,valid", [
    ("Find the area of a rectangular rug measuring 7 m by 4 m.", "7 × 4 = 28 m²", True),
    ("Find the area of a rectangular rug measuring 7 m by 4 m.", "7 * 4 = 29 m^2", False),
    ("Find the area of a rectangular rug measuring 7 m by 4 m.", "7 * 4 = 28 cm^2", False),
    ("Find the area of a rectangular prism 10 m by 6 m by 4 m.", "288 m²", False),
    ("Find the perimeter of a rectangular field 7 m by 4 m.", "2 * (7 + 4) = 22 m", False),
])
def test_rectangle_alignment(question, answer, valid):
    from ai.geometry import rectangle_task, valid_rectangle
    seed = "Calculate the area of a rectangle with length 8 cm and width 5 cm."
    assert rectangle_task(seed) == "area"
    assert valid_rectangle("area", question, answer) == valid


def test_rectangle_perimeter():
    from ai.geometry import valid_rectangle
    assert valid_rectangle("perimeter", "Find the perimeter of a rectangular field 7 m by 4 m.",
                           "2 * (7 + 4) = 22 m")
