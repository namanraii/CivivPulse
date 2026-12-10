"""Offline tests for agents.urgency_scorer (Gemini client is stubbed).

Run from ``backend/``: ``python -m pytest tests``.
"""
import json
import os
import sys
import types
from unittest.mock import MagicMock

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("GEMINI_API_KEY", "test-key")

from agents import urgency_scorer as us  # noqa: E402


@pytest.fixture()
def fake_model(monkeypatch):
    client = MagicMock(name="genai-client")
    monkeypatch.setattr(us, "client", client)

    def respond(score):
        payload = {"urgency_score": score, "justification": "because"}
        client.models.generate_content.return_value = types.SimpleNamespace(text=json.dumps(payload))

    return respond


def _score():
    return us.calculate_urgency("Pothole", "Infrastructure", "Deep pothole", "High", 3)


@pytest.mark.parametrize("raw, expected", [(1, 1), (57, 57), (100, 100)])
def test_in_range_scores_are_unchanged(fake_model, raw, expected):
    fake_model(raw)
    result = _score()
    assert result.urgency_score == expected
    assert result.justification == "because"


@pytest.mark.parametrize("raw, expected", [(0, 1), (-20, 1), (101, 100), (150, 100)])
def test_out_of_range_scores_are_clamped(fake_model, raw, expected):
    fake_model(raw)
    assert _score().urgency_score == expected
