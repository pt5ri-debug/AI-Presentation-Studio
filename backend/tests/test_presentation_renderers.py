"""Renderer tests: PPTX structure, editability, notes, Arabic and PDF validation."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pytest
from app.core.errors import ValidationFailed
from app.presentation import pdf_export
from fastapi.testclient import TestClient
from PIL import Image
from pptx import Presentation as PptxPresentation
from pptx.util import Inches
from pypdf import PdfReader
from tests.support.presentation_helpers import build_deck, generated_deck, new_presentation


def _export(api: TestClient, presentation_id: str, kind: str) -> bytes:
    response = api.post(f"/api/v1/presentations/{presentation_id}/exports/{kind}", json={})
    assert response.status_code == 201, response.text
    record = response.json()
    download = api.get(f"/api/v1/presentations/exports/{record['id']}/download")
    assert download.status_code == 200
    return download.content


def _pptx_bytes(api: TestClient) -> bytes:
    _, detail = generated_deck(api)
    return _export(api, detail["id"], "pptx")


def test_pptx_is_a_real_editable_deck(api: TestClient) -> None:
    content = _pptx_bytes(api)
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        names = archive.namelist()
        slides = [name for name in names if name.startswith("ppt/slides/slide")]
        notes = [name for name in names if name.startswith("ppt/notesSlides/notesSlide")]
        charts = [name for name in names if name.startswith("ppt/charts/chart")]
        slide_xml = archive.read("ppt/slides/slide1.xml").decode("utf-8")
        all_xml = "".join(
            archive.read(name).decode("utf-8", "ignore")
            for name in names
            if name.startswith("ppt/slides/slide")
        )

    assert len(slides) >= 10
    assert notes, "trainer notes must be exported as PowerPoint notes"
    assert charts, "numeric content must become a native chart"
    assert slide_xml.count("<a:t>") > 0
    assert "Encapsulation" in all_xml
    assert "<a:tbl>" in all_xml or "<p:tbl>" in all_xml


def test_pptx_notes_contain_the_trainer_guide(api: TestClient) -> None:
    content = _pptx_bytes(api)
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        notes_xml = "".join(
            archive.read(name).decode("utf-8", "ignore")
            for name in archive.namelist()
            if name.startswith("ppt/notesSlides/notesSlide")
        )
    assert "Welcome the group" in notes_xml
    assert "Recap the three key ideas" in notes_xml


def test_pptx_can_be_reopened_edited_and_saved(api: TestClient) -> None:
    content = _pptx_bytes(api)
    deck = PptxPresentation(io.BytesIO(content))
    assert deck.slide_width == Inches(13.333)
    assert len(deck.slides) >= 10
    first = deck.slides[0]
    text_shapes = [
        shape for shape in first.shapes if shape.has_text_frame and shape.text_frame.text.strip()
    ]
    assert text_shapes
    text_shapes[0].text_frame.paragraphs[0].runs[0].text = "Edited after export"
    buffer = io.BytesIO()
    deck.save(buffer)
    reopened = PptxPresentation(io.BytesIO(buffer.getvalue()))
    assert "Edited after export" in " ".join(
        shape.text_frame.text for shape in reopened.slides[0].shapes if shape.has_text_frame
    )


def test_pptx_arabic_deck_preserves_text_and_rtl(api: TestClient) -> None:
    ids = build_deck(api, language="ar")
    presentation = new_presentation(api, ids, language="ar")
    api.post(f"/api/v1/presentations/{presentation['id']}/plan", json={})
    detail = api.post(f"/api/v1/presentations/{presentation['id']}/generate", json={}).json()
    content = _export(api, detail["id"], "pptx")
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        slide_xml = archive.read("ppt/slides/slide1.xml").decode("utf-8")
    assert "أمن الشبكات" in slide_xml
    assert 'rtl="1"' in slide_xml


def test_pptx_embeds_uploaded_images(api: TestClient) -> None:
    _, detail = generated_deck(api)
    presentation_id = detail["id"]
    buffer = io.BytesIO()
    Image.new("RGB", (400, 200), (18, 128, 92)).save(buffer, format="PNG")
    upload = api.post(
        f"/api/v1/presentations/{presentation_id}/assets",
        files={"file": ("photo.png", buffer.getvalue(), "image/png")},
    ).json()
    slide = next(slide for slide in detail["slides"] if slide["layout"] == "topic_intro")
    body = dict(slide["body"])
    body["image"] = {"asset_id": upload["id"], "caption": "Network diagram"}
    api.patch(f"/api/v1/presentations/slides/{slide['id']}", json={"body": body})

    content = _export(api, presentation_id, "pptx")
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        media = [name for name in archive.namelist() if name.startswith("ppt/media/")]
        assert media
        assert any(name.endswith(".png") for name in media)


def test_pptx_omits_notes_when_disabled(api: TestClient) -> None:
    _, detail = generated_deck(api)
    api.patch(f"/api/v1/presentations/{detail['id']}", json={"include_notes": False})
    content = _export(api, detail["id"], "pptx")
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        notes = [
            name for name in archive.namelist() if name.startswith("ppt/notesSlides/notesSlide")
        ]
    assert notes == []


def test_pdf_export_is_valid_and_page_sized(
    api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(pdf_export, "find_soffice", lambda: None)
    _, detail = generated_deck(api)
    content = _export(api, detail["id"], "pdf")
    reader = PdfReader(io.BytesIO(content))
    assert len(reader.pages) == len(detail["slides"])
    box = reader.pages[0].mediabox
    assert round(float(box.width)) == round(13.333 * 72)
    assert round(float(box.height)) == 540
    text = "".join(page.extract_text() or "" for page in reader.pages[:4])
    assert "Network" in text or "Encapsulation" in text


def test_pdf_arabic_deck_renders_all_pages(
    api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(pdf_export, "find_soffice", lambda: None)
    ids = build_deck(api, language="ar")
    presentation = new_presentation(api, ids, language="ar")
    api.post(f"/api/v1/presentations/{presentation['id']}/plan", json={})
    detail = api.post(f"/api/v1/presentations/{presentation['id']}/generate", json={}).json()
    content = _export(api, detail["id"], "pdf")
    reader = PdfReader(io.BytesIO(content))
    assert len(reader.pages) == len(detail["slides"])
    assert any((page.extract_text() or "").strip() for page in reader.pages)


def test_pdf_validation_rejects_a_renamed_pptx(tmp_path: Path) -> None:
    fake = tmp_path / "deck.pdf"
    fake.write_bytes(b"PK\x03\x04 not a pdf")
    with pytest.raises(ValidationFailed):
        pdf_export._validate_pdf(fake, 13.333, 7.5)


def test_failed_export_is_recorded_not_hidden(
    api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, detail = generated_deck(api)

    def boom(**_: object) -> None:
        raise RuntimeError("renderer exploded")

    monkeypatch.setattr("app.services.presentations.render_pptx", boom)
    with pytest.raises(RuntimeError):
        api.post(f"/api/v1/presentations/{detail['id']}/exports/pptx", json={})
    exports = api.get(f"/api/v1/presentations/{detail['id']}/exports").json()["items"]
    failed = [record for record in exports if record["status"] == "failed"]
    assert failed
    assert "renderer exploded" in failed[0]["error"]
    assert api.get(f"/api/v1/presentations/exports/{failed[0]['id']}/download").status_code == 404
