from unittest.mock import Mock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from backend.app import main
from backend.app.schemas import VariationRequest, VerifyRequest


@pytest.mark.parametrize("question", ["??????????", "          ", "       abc        "])
def test_invalid_question(question):
    with pytest.raises(ValidationError):
        VariationRequest(question=question, num_variations=1)


def test_verification_text():
    question = "What is the result?"
    with pytest.raises(ValidationError):
        VerifyRequest(question=question, generated_answer="?")
    assert VerifyRequest(question=question, generated_answer=" 0 ").generated_answer == "0"


def test_rollback_on_second_insert(monkeypatch):
    db = Mock()
    monkeypatch.setattr(main, "analyze_question", Mock(return_value={}))
    monkeypatch.setattr(main, "generate_variations", Mock(return_value=[{}, {}]))
    save = Mock(side_effect=[None, SQLAlchemyError("failed")])
    monkeypatch.setattr(main, "create_variation", save)
    request = VariationRequest(question="Explain cache misses.", num_variations=2)
    with pytest.raises(HTTPException) as caught:
        main.generate_question_variations(request, db)
    assert caught.value.status_code == 503
    db.commit.assert_not_called()
    assert save.call_count == 2
    assert all(call.kwargs["commit"] is False for call in save.call_args_list)
    assert db.rollback.call_count == 2
