"""Offline tests for agents.issue_analyzer (Gemini client is stubbed).

Run from ``backend/``: ``python -m pytest tests``.
"""
from io import BytesIO
import json
import os
import sys
import types
from unittest.mock import MagicMock

from PIL import Image, UnidentifiedImageError
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("GEMINI_API_KEY", "test-key")

from agents import issue_analyzer as ia  # noqa: E402


def _make_png_bytes() -> bytes:
    buf = BytesIO()
    Image.new("RGB", (4, 4), color="red").save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture()
def fake_model(monkeypatch):
    client = MagicMock(name="genai-client")
    monkeypatch.setattr(ia, "client", client)

    def respond(severity="High", **overrides):
        payload = {
            "title": "Deep pothole on Main St",
            "category": "Infrastructure",
            "description": "Large pothole obstructing traffic.",
            "severity": severity,
            "tags": ["pothole", "road"],
            **overrides,
        }
        client.models.generate_content.return_value = types.SimpleNamespace(
            text=json.dumps(payload)
        )
        return client

    return respond


@pytest.mark.parametrize("raw", ["Low", "Medium", "High"])
def test_canonical_severities_are_unchanged(fake_model, raw):
    fake_model(severity=raw)
    result = ia.analyze_issue(_make_png_bytes())
    assert result.severity == raw
    assert result.title == "Deep pothole on Main St"
    assert result.tags == ["pothole", "road"]


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("low", "Low"),
        ("HIGH", "High"),
        ("  Medium  ", "Medium"),
        ("Critical", "High"),
        ("severe", "High"),
        ("Moderate", "Medium"),
    ],
)
def test_severity_variants_and_synonyms_are_normalized(fake_model, raw, expected):
    fake_model(severity=raw)
    result = ia.analyze_issue(_make_png_bytes())
    assert result.severity == expected


@pytest.mark.parametrize("raw", ["", "   ", "unknown"])
def test_unrecognized_severity_falls_back_to_low(fake_model, raw):
    fake_model(severity=raw)
    result = ia.analyze_issue(_make_png_bytes())
    assert result.severity == "Low"


def test_user_description_is_included_in_prompt_when_provided(fake_model):
    client = fake_model(severity="Medium")
    ia.analyze_issue(_make_png_bytes(), user_description="Near the school gate")
    contents = client.models.generate_content.call_args.kwargs["contents"]
    assert "User's Description: Near the school gate" in contents[1]


def test_blank_user_description_omits_user_section(fake_model):
    client = fake_model(severity="Low")
    ia.analyze_issue(_make_png_bytes())
    contents = client.models.generate_content.call_args.kwargs["contents"]
    assert "User's Description:" not in contents[1]


def test_invalid_image_bytes_fail_before_calling_model(fake_model):
    client = fake_model()
    with pytest.raises(UnidentifiedImageError):
        ia.analyze_issue(b"not-an-image")
    client.models.generate_content.assert_not_called()
