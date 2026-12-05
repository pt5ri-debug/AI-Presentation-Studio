"""Structured-output validation, JSON extraction and the bounded repair prompt."""

from __future__ import annotations

import pytest
from app.ai.errors import StructuredOutputError
from app.ai.validator import (
    MAX_REPAIR_PROMPT_CHARS,
    build_repair_prompt,
    extract_json,
    parse_structured,
    validate_payload,
)

SCHEMA = {
    "type": "object",
    "required": ["items"],
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["title"],
                "properties": {"title": {"type": "string"}},
            },
        },
        "level": {"type": "string", "enum": ["beginner", "advanced"]},
    },
}


def test_plain_json_is_parsed() -> None:
    assert extract_json('{"items": []}') == {"items": []}


def test_fenced_json_is_parsed() -> None:
    assert extract_json('```json\n{"items": []}\n```') == {"items": []}


def test_json_embedded_in_prose_is_parsed() -> None:
    assert extract_json('Here you go: {"items": []} — done.') == {"items": []}


def test_non_json_raises() -> None:
    with pytest.raises(StructuredOutputError):
        extract_json("no json in this answer")


def test_valid_payload_has_no_violations() -> None:
    assert validate_payload({"items": [{"title": "A"}], "level": "beginner"}, SCHEMA) == []


def test_missing_required_and_wrong_types_are_reported() -> None:
    violations = validate_payload({"items": [{"title": 5}], "level": "expert"}, SCHEMA)

    assert any("items[0].title" in item for item in violations)
    assert any("level" in item and "expected one of" in item for item in violations)


def test_missing_required_key_is_reported() -> None:
    violations = validate_payload({}, SCHEMA)

    assert any("$.items" in item and "required" in item for item in violations)


def test_parse_structured_returns_payload() -> None:
    assert parse_structured('{"items": []}', SCHEMA) == {"items": []}


def test_parse_structured_rejects_schema_violation() -> None:
    with pytest.raises(StructuredOutputError) as excinfo:
        parse_structured('{"items": "not a list"}', SCHEMA)

    assert excinfo.value.details["violations"]


def test_repair_prompt_is_bounded_and_explains_the_problem() -> None:
    error = StructuredOutputError(details={"violations": ["$.items: required property is missing"]})

    prompt = build_repair_prompt("x" * 20_000, error)

    assert len(prompt) < MAX_REPAIR_PROMPT_CHARS + 500
    assert "required property is missing" in prompt
    assert "Return only corrected JSON" in prompt
