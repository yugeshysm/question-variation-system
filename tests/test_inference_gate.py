from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError
from backend.app import inference_gate as gate


def test_release_on_error(monkeypatch):
    conn = MagicMock()
    conn.execute.return_value.scalar_one.return_value = True
    monkeypatch.setattr(gate.lock_engine, 'connect', lambda: conn)
    with pytest.raises(RuntimeError):
        with gate.shared_inference_slot():
            conn.close.assert_not_called()
            raise RuntimeError()
    conn.commit.assert_called_once()
    conn.close.assert_called_once()


def test_busy_gate(monkeypatch):
    conn = MagicMock()
    conn.execute.return_value.scalar_one.return_value = False
    monkeypatch.setattr(gate.lock_engine, 'connect', lambda: conn)
    with pytest.raises(HTTPException) as exc:
        with gate.shared_inference_slot():
            pytest.fail('must not enter busy gate')
    assert exc.value.status_code == 429
    conn.close.assert_called_once()


def test_connect_failure(monkeypatch):
    monkeypatch.setattr(gate.lock_engine, 'connect', MagicMock(side_effect=SQLAlchemyError()))
    with pytest.raises(HTTPException) as exc:
        with gate.shared_inference_slot():
            pytest.fail('must fail closed')
    assert exc.value.status_code == 503


def test_query_failure_closes_connection(monkeypatch):
    conn = MagicMock()
    conn.execute.side_effect = SQLAlchemyError()
    monkeypatch.setattr(gate.lock_engine, 'connect', lambda: conn)
    with pytest.raises(HTTPException) as exc:
        with gate.shared_inference_slot():
            pytest.fail('must fail closed')
    assert exc.value.status_code == 503
    conn.close.assert_called_once()
