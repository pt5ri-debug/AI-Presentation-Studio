"""Structured-output validation with a single bounded repair attempt.

The validator implements the JSON Schema subset the app actually uses: object
and array types, ``required``, ``properties``, ``items`` and ``enum``. Anything
outside that subset is ignored rather than silently accepted as valid.
"""

from __future__ import annotations

import json
from typing import Any

from app.ai.errors import StructuredOutputError

MAX_REPAIR_PROMPT_CHARS = 4000


def extract_json(text: str) -> Any:
    """Parse JSON from model output, tolerating fenced blocks and prose wrappers."""
    candidate = text.strip()
    if candidate.startswith("```"):
        candidate = candidate.split("```", 2)[1] if candidate.count("```") >= 2 else candidate
        candidate = candidate.removeprefix("json").strip()
    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        pass
    start = candidate.find("{")
    end = candidate.rfind("}")
    if start != -1 and end > start:
        try:
            return json.loads(candidate[start : end + 1])
        except json.JSONDecodeError as exc:
            raise StructuredOutputError(
                details={"reason": "invalid_json", "position": exc.pos}
            ) from exc
    raise StructuredOutputError(details={"reason": "no_json_object"})


def validate_payload(payload: Any, schema: dict[str, Any] | None) -> list[str]:
    """Return human-readable violations; an empty list means valid."""
    if schema is None:
        return []
    errors: list[str] = []
    _validate(payload, schema, path="$", errors=errors)
    return errors


def _validate(value: Any, schema: dict[str, Any], *, path: str, errors: list[str]) -> None:
    expected = schema.get("type")
    if expected == "object":
        if not isinstance(value, dict):
            errors.append(f"{path}: expected an object")
            return
        for key in schema.get("required", []) or []:
            if key not in value:
                errors.append(f"{path}.{key}: required property is missing")
        properties = schema.get("properties") or {}
        for key, child in properties.items():
            if key in value and isinstance(child, dict):
                _validate(value[key], child, path=f"{path}.{key}", errors=errors)
        return
    if expected == "array":
        if not isinstance(value, list):
            errors.append(f"{path}: expected an array")
            return
        items = schema.get("items")
        if isinstance(items, dict):
            for index, item in enumerate(value):
                _validate(item, items, path=f"{path}[{index}]", errors=errors)
        return
    if expected == "string" and not isinstance(value, str):
        errors.append(f"{path}: expected a string")
    if expected == "number" and not isinstance(value, int | float):
        errors.append(f"{path}: expected a number")
    if expected == "integer" and not isinstance(value, int):
        errors.append(f"{path}: expected an integer")
    if expected == "boolean" and not isinstance(value, bool):
        errors.append(f"{path}: expected a boolean")
    enum = schema.get("enum")
    if isinstance(enum, list) and value not in enum:
        errors.append(f"{path}: expected one of {enum}")


def parse_structured(text: str, schema: dict[str, Any] | None) -> dict[str, Any] | None:
    """Parse and validate; raises ``StructuredOutputError`` with the violations."""
    if schema is None:
        return None
    payload = extract_json(text)
    violations = validate_payload(payload, schema)
    if violations:
        raise StructuredOutputError(details={"violations": violations[:20]})
    return payload if isinstance(payload, dict) else {"value": payload}


def build_repair_prompt(original: str, error: StructuredOutputError) -> str:
    """Ask for a corrected response; the original answer is truncated to stay bounded."""
    violations = error.details.get("violations")
    reason = error.details.get("reason")
    problem = violations if violations else reason
    trimmed = original[:MAX_REPAIR_PROMPT_CHARS]
    return (
        "The previous answer could not be parsed or did not match the required JSON schema.\n"
        f"Problems: {json.dumps(problem, ensure_ascii=False)}\n"
        "Return only corrected JSON that satisfies the schema. Do not add commentary.\n"
        f"Previous answer:\n{trimmed}"
    )
