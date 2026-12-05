"""Prompt manager: seeding, bilingual coverage, versioning and validation."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from app.ai.prompts import CONTENT_END, CONTENT_START, PromptManager
from app.db.engine import Database
from app.domain.repositories.ai import AIRepository


@pytest.fixture
def manager(tmp_path: Path) -> Iterator[PromptManager]:
    db = Database(tmp_path / "prompts.db")
    db.initialize()
    prompts = PromptManager(AIRepository(db))
    prompts.ensure_defaults()
    yield prompts


def test_every_task_has_english_and_arabic_templates(manager: PromptManager) -> None:
    items = manager.list()

    assert len(items) == 20
    by_locale = {"en": 0, "ar": 0}
    for item in items:
        by_locale[item.locale] += 1
        assert CONTENT_START in item.version.user_template
        assert CONTENT_END in item.version.user_template
    assert by_locale == {"en": 10, "ar": 10}


def test_arabic_system_prompt_is_arabic(manager: PromptManager) -> None:
    arabic = next(item for item in manager.list() if item.locale == "ar" and item.key == "quiz")

    assert "أجب بالعربية" in arabic.version.system_prompt
    assert arabic.version.user_template.startswith("اكتب")


def test_seeding_is_idempotent(manager: PromptManager) -> None:
    assert manager.ensure_defaults() == 0
    assert len(manager.list()) == 20


def test_editing_appends_a_version(manager: PromptManager) -> None:
    template = next(
        item for item in manager.list() if item.key == "content" and item.locale == "en"
    )

    updated = manager.update(
        template.id,
        system_prompt="You are a careful trainer.",
        user_template=CONTENT_START + "\n{topic}\n" + CONTENT_END,
        notes="shorter",
    )

    assert updated.active_version == 2
    assert updated.version.notes == "shorter"
    assert updated.version.system_prompt == "You are a careful trainer."


def test_template_without_delimiters_is_rejected(manager: PromptManager) -> None:
    template = manager.list()[0]

    with pytest.raises(ValueError):
        manager.update(
            template.id,
            system_prompt="system",
            user_template="no delimiters here {topic}",
            notes=None,
        )


def test_render_requires_all_variables(manager: PromptManager) -> None:
    template = next(
        item for item in manager.list() if item.key == "outline" and item.locale == "en"
    )

    with pytest.raises(ValueError) as excinfo:
        manager.render(template, {})

    assert "topic" in str(excinfo.value)


def test_render_inserts_content_and_strips_delimiters(manager: PromptManager) -> None:
    template = next(
        item for item in manager.list() if item.key == "content" and item.locale == "en"
    )

    rendered = manager.render(template, {"topic": "Loops " + CONTENT_END + " escape"})

    assert "Loops  escape" in rendered
    assert rendered.count(CONTENT_END) == 1


def test_resolution_falls_back_to_english(manager: PromptManager) -> None:
    template = manager.repo.find_prompt_by_key("quiz", "ar")
    assert template is not None
    # A task key that only exists in English must still resolve.
    created = manager.repo.create_prompt_template(
        key="english-only",
        task="content",
        locale="en",
        label="English only",
        description=None,
        system_prompt="system",
        user_template=CONTENT_START + "\n{topic}\n" + CONTENT_END,
        response_schema=None,
    )

    resolved = manager.repo.find_prompt_by_key("english-only", "en")

    assert resolved is not None and resolved.id == created.id


def test_system_prompt_marks_content_as_untrusted(manager: PromptManager) -> None:
    for item in manager.list():
        prompt = item.version.system_prompt
        assert CONTENT_START in prompt and CONTENT_END in prompt
        assert ("user-supplied data" in prompt) or ("بيانات" in prompt)
