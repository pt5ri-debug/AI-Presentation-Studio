"""Typography, text measurement and direction handling.

The measurement here is deliberately approximate: it is used to *plan* and to
*validate* slide capacity before a renderer touches the text. The PPTX and PDF
renderers re-use the same estimates so a plan that fits in the model also fits on
the slide, and any residual overflow is reported rather than truncated.
"""

from __future__ import annotations

import re
import unicodedata

ARABIC_RANGE = range(0x0600, 0x0700)
ARABIC_PRESENTATION = range(0xFB50, 0xFEFF)
MIN_FONT_PT = 11
LINE_SPACING = 1.22


def is_arabic_char(char: str) -> bool:
    code = ord(char)
    return code in ARABIC_RANGE or code in ARABIC_PRESENTATION


def arabic_ratio(text: str) -> float:
    letters = [char for char in text if char.isalpha()]
    if not letters:
        return 0.0
    return sum(1 for char in letters if is_arabic_char(char)) / len(letters)


def detect_direction(text: str, language: str = "en") -> str:
    """Return ``rtl`` when the text is predominantly Arabic, else ``ltr``."""
    if language == "ar":
        return "rtl"
    if language == "en":
        return "ltr"
    return "rtl" if arabic_ratio(text) >= 0.4 else "ltr"


def has_arabic(text: str) -> bool:
    return any(is_arabic_char(char) for char in text)


def strip_control(text: str) -> str:
    return "".join(char for char in text if unicodedata.category(char)[0] != "C" or char in "\n\t")


def normalise_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def average_char_width_pt(font_size_pt: float, direction: str) -> float:
    """Average glyph advance in points for a proportional UI font."""
    factor = 0.53 if direction == "rtl" else 0.49
    return font_size_pt * factor


def chars_per_line(width_in: float, font_size_pt: float, direction: str) -> int:
    usable = max(width_in, 0.2) * 72
    return max(8, int(usable / average_char_width_pt(font_size_pt, direction)))


def wrap_text(text: str, width_in: float, font_size_pt: float, direction: str) -> list[str]:
    """Greedy word wrap using the estimated character budget per line."""
    limit = chars_per_line(width_in, font_size_pt, direction)
    lines: list[str] = []
    for paragraph in str(text).splitlines() or [""]:
        words = paragraph.split()
        if not words:
            lines.append("")
            continue
        current = words[0]
        for word in words[1:]:
            candidate = f"{current} {word}"
            if len(candidate) <= limit:
                current = candidate
            else:
                lines.append(current)
                current = word
        lines.append(current)
    return lines


def text_height_in(
    text: str, width_in: float, font_size_pt: float, direction: str, *, bullets: bool = False
) -> float:
    lines = wrap_text(text, width_in, font_size_pt, direction)
    if bullets:
        # Bullet glyphs and hanging indents cost a little horizontal room.
        lines = wrap_text(text, max(width_in - 0.3, 0.5), font_size_pt, direction)
    return len(lines) * font_size_pt * LINE_SPACING / 72


def fits(text: str, width_in: float, height_in: float, font_size_pt: float, direction: str) -> bool:
    return text_height_in(text, width_in, font_size_pt, direction) <= height_in + 0.02


def fit_font_size(
    text: str,
    width_in: float,
    height_in: float,
    preferred_pt: float,
    direction: str,
    *,
    minimum_pt: float = MIN_FONT_PT,
) -> tuple[float, bool]:
    """Largest size at or below ``preferred_pt`` that fits, and whether it fits."""
    size = preferred_pt
    while size >= minimum_pt:
        if fits(text, width_in, height_in, size, direction):
            return size, True
        size -= 1
    return minimum_pt, fits(text, width_in, height_in, minimum_pt, direction)


def estimate_bullets_per_slide(
    width_in: float, height_in: float, font_size_pt: float, direction: str
) -> int:
    line_height = font_size_pt * LINE_SPACING / 72
    lines = max(1, int(height_in / line_height))
    # Two-line bullets are the common case; never plan more than six.
    return max(1, min(6, lines // 2))


def split_bullets(
    bullets: list[str], width_in: float, height_in: float, font_size_pt: float, direction: str
) -> list[list[str]]:
    """Split bullets into groups that each fit the box without truncation."""
    groups: list[list[str]] = []
    current: list[str] = []
    used = 0.0
    for bullet in bullets:
        height = text_height_in(bullet, width_in, font_size_pt, direction, bullets=True)
        if current and used + height > height_in:
            groups.append(current)
            current = []
            used = 0.0
        current.append(bullet)
        used += height
    if current:
        groups.append(current)
    return groups or [[]]


def shorten(text: str, limit: int) -> str:
    """Shorten at a word boundary for a caption; never used for slide body text."""
    clean = normalise_whitespace(text)
    if len(clean) <= limit:
        return clean
    cut = clean[:limit].rsplit(" ", 1)[0]
    return f"{cut}…"
