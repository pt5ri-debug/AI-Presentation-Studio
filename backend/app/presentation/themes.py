"""Theme manager.

Ten built-in professional themes plus project-scoped custom themes. A theme is
pure tokens; applying one only changes colours and typography, never slide
content.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.domain.schemas.presentation import Theme, ThemeTokens


@dataclass(frozen=True)
class BuiltinTheme:
    key: str
    name: str
    description: str
    tokens: ThemeTokens


def _tokens(**overrides: object) -> ThemeTokens:
    return ThemeTokens(**overrides)  # type: ignore[arg-type]


BUILTIN_THEMES: dict[str, BuiltinTheme] = {
    "corporate": BuiltinTheme(
        "corporate",
        "Corporate Professional",
        "Navy and blue, restrained and formal.",
        _tokens(
            primary="#1F3B73",
            secondary="#1F6FEB",
            accent="#C9A227",
            background="#FFFFFF",
            surface="#EEF2F9",
            text="#131A2A",
            muted="#4D5872",
        ),
    ),
    "minimal": BuiltinTheme(
        "minimal",
        "Modern Minimal",
        "Lots of white space, one accent colour.",
        _tokens(
            primary="#111827",
            secondary="#6B7280",
            accent="#10B981",
            background="#FFFFFF",
            surface="#F9FAFB",
            text="#111827",
            muted="#6B7280",
        ),
    ),
    "technical": BuiltinTheme(
        "technical",
        "Technical Engineering",
        "Blue-grey with monospaced captions.",
        _tokens(
            primary="#0F2B46",
            secondary="#0EA5E9",
            accent="#F59E0B",
            background="#FFFFFF",
            surface="#E8F1F8",
            text="#0F172A",
            muted="#475569",
            heading_font="Segoe UI Semibold",
            body_font="Segoe UI",
        ),
    ),
    "academic": BuiltinTheme(
        "academic",
        "Academic Training",
        "Serif headings, generous line spacing.",
        _tokens(
            primary="#3B2F2F",
            secondary="#7C5E48",
            accent="#A0522D",
            background="#FFFDF8",
            surface="#F5EFE6",
            text="#2B2321",
            muted="#6B5B52",
            heading_font="Georgia",
            body_font="Georgia",
        ),
    ),
    "industrial": BuiltinTheme(
        "industrial",
        "Industrial Training",
        "Dark steel with safety orange.",
        _tokens(
            primary="#263238",
            secondary="#455A64",
            accent="#F57C00",
            background="#FFFFFF",
            surface="#ECEFF1",
            text="#1C262B",
            muted="#546E7A",
        ),
    ),
    "executive": BuiltinTheme(
        "executive",
        "Executive Presentation",
        "Charcoal and gold, large titles.",
        _tokens(
            primary="#1A1A1A",
            secondary="#4A4A4A",
            accent="#B08D57",
            background="#FFFFFF",
            surface="#F4F1EC",
            text="#1A1A1A",
            muted="#5C5C5C",
            title_size=38,
        ),
    ),
    "safety": BuiltinTheme(
        "safety",
        "Safety Training",
        "High contrast with warning accents.",
        _tokens(
            primary="#7A1F1F",
            secondary="#B3261E",
            accent="#F2A900",
            background="#FFFFFF",
            surface="#FBEDEC",
            text="#2A1414",
            muted="#6B3A3A",
        ),
    ),
    "workshop": BuiltinTheme(
        "workshop",
        "Workshop Style",
        "Warm, informal, activity focused.",
        _tokens(
            primary="#2E4057",
            secondary="#048A81",
            accent="#E4572E",
            background="#FFFCF7",
            surface="#EFF6F5",
            text="#22303F",
            muted="#4F6272",
        ),
    ),
    "visual": BuiltinTheme(
        "visual",
        "Visual Learning",
        "Bright accents for diagrams and cards.",
        _tokens(
            primary="#4C1D95",
            secondary="#7C3AED",
            accent="#F59E0B",
            background="#FFFFFF",
            surface="#F5F3FF",
            text="#1F1235",
            muted="#5B4B72",
        ),
    ),
    "data": BuiltinTheme(
        "data",
        "Data-Driven Presentation",
        "Neutral ground for charts and tables.",
        _tokens(
            primary="#0B3C5D",
            secondary="#328CC1",
            accent="#D9B310",
            background="#FFFFFF",
            surface="#EDF3F7",
            text="#0B1F2A",
            muted="#45606F",
            chart_colors=["#0B3C5D", "#328CC1", "#D9B310", "#9BC53D", "#C3423F"],
        ),
    ),
}

DEFAULT_THEME_KEY = "corporate"


def builtin_theme(key: str) -> BuiltinTheme | None:
    return BUILTIN_THEMES.get(key)


def builtin_theme_list() -> list[Theme]:
    return [
        Theme(
            id=f"builtin:{theme.key}",
            key=theme.key,
            name=theme.name,
            description=theme.description,
            tokens=theme.tokens,
            builtin=True,
        )
        for theme in BUILTIN_THEMES.values()
    ]


def resolve_tokens(theme: Theme | None, fallback_key: str) -> tuple[str, ThemeTokens]:
    """Return the theme key and tokens, falling back to a built-in theme."""
    if theme is not None:
        return theme.key, theme.tokens
    fallback = BUILTIN_THEMES.get(fallback_key) or BUILTIN_THEMES[DEFAULT_THEME_KEY]
    return fallback.key, fallback.tokens


def is_dark(tokens: ThemeTokens) -> bool:
    value = tokens.background.lstrip("#")
    red, green, blue = (int(value[i : i + 2], 16) for i in (0, 2, 4))
    return (0.299 * red + 0.587 * green + 0.114 * blue) < 140
