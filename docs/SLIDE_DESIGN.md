# Slide Design System — AI Presentation Studio

## 1. Goals

Consistent, professional training decks that stay readable on a projector and in
print, for both English (LTR) and Arabic (RTL), generated without manual layout
work but fully editable afterwards.

## 2. Slide size and grid

* 16:9, 13.333 × 7.5 in (33.87 × 19.05 cm).
* 12-column grid, 0.5 in outer margin, 0.25 in gutter.
* Title zone: top 1.4 in. Content zone: 1.6–6.6 in. Footer zone: 6.7–7.2 in.
* Safe text area never exceeds 11.8 in width; images bleed only to the margin.

## 3. Typography

| Role | Latin | Arabic | Size |
| --- | --- | --- | --- |
| Title | Segoe UI Semibold | Noto Naskh Arabic Bold | 30–34 pt |
| Subtitle | Segoe UI | Noto Naskh Arabic | 20–22 pt |
| Body | Segoe UI | Noto Naskh Arabic | 16–18 pt |
| Caption / source | Segoe UI | Noto Naskh Arabic | 11–12 pt |
| Code | Cascadia Mono | — | 13–14 pt |

Rules: maximum 6 bullets per slide, 12 words per bullet, line height ≥ 1.2,
never below 11 pt, never all-caps for Arabic.

## 4. Colour

* Neutral surface `#FFFFFF`, ink `#131A2A`, muted `#4D5872`.
* Accent `#1F6FEB`, secondary `#7B5CF0`, success `#12805C`, warning `#B25E09`,
  danger `#C0362C`.
* Contrast ≥ 4.5:1 for body text, ≥ 3:1 for large text and chart labels.
* Charts use a colour-blind-safe sequence; colour is never the only encoding.

## 5. Layout catalogue (Phase 5)

| Layout | Purpose |
| --- | --- |
| `title` | Deck and day openers |
| `agenda` | Day plan with timings |
| `objectives` | Measurable learning objectives |
| `bullets` | Explanations, max 6 bullets |
| `two-column` | Concept + example |
| `image-right` / `image-left` | Visual explanation |
| `diagram` | Process, architecture, concept map |
| `table` | Comparisons, parameters, dos/don'ts |
| `code` | Commands and snippets |
| `exercise` | Task, constraints, expected result |
| `quiz` | Question, options, answer reveal |
| `summary` | Key takeaways |
| `references` | Verified sources |

Each layout declares slots (title, body, media, footer) and constraints
(max characters, max lines). Generators fill slots; the QA engine verifies them.

## 6. RTL rules

* Arabic decks set paragraph direction RTL and alignment right; bullets indent
  from the right; table columns mirror; arrows in diagrams flip horizontally.
* Mixed content: Latin identifiers keep LTR runs, numbers use Arabic-Indic digits
  only if the glossary says so — otherwise Western digits.
* Fonts are embedded in PDF export; PPTX relies on system fonts but declares a
  fallback chain.

## 7. Diagram generation

Diagrams are produced as declarative specs (`nodes`, `edges`, `groups`) rendered
to SVG, then rasterised for PPTX. This keeps them editable, theme-aware and
translatable, and avoids AI-generated pixel images with garbled labels.

## 8. Quality rules (enforced in Phase 6)

1. No text box overflow: measure with the target font metrics before export.
2. No overlapping objects outside intentional decorative layers.
3. Every image referenced exists and has a non-zero size; alt text present.
4. Fonts used in PDF are embedded and declared.
5. Direction is correct per slide language; no mirrored punctuation artifacts.
6. Consistent title case, no orphan bullets, no more than 6 bullets.
7. Slide numbers and footers present except on section dividers.
8. Every quiz answer matches its key; every reference has a URL or DOI.

## 9. PowerPoint generation

* PptxGenJS masters define theme fonts, colours and background.
* One master per language direction to avoid per-slide overrides.
* Speaker notes carry trainer notes with timing markers (`[10 min]`).
* Tables use native PPTX tables (not images) so they stay editable.
* Output is validated by reopening with python-pptx and asserting slide count,
  shape bounds and notes presence.
