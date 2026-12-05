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

PPTX declares these fonts and relies on the Windows system font stack. PDF
embeds DejaVu Sans (body) and DejaVu Serif (titles), which cover Latin and
Arabic, so exports render identically on machines without Microsoft fonts.

Rules: maximum 6 bullets per slide, 12 words per bullet, line height ≥ 1.2,
never all-caps for Arabic. `typography.fit_font_size` shrinks text to fit its
slot and never goes below 12 pt; content that still does not fit raises a
composition warning rather than overflowing silently.

## 4. Colour

* Neutral surface `#FFFFFF`, ink `#131A2A`, muted `#4D5872`.
* Accent `#1F6FEB`, secondary `#7B5CF0`, success `#12805C`, warning `#B25E09`,
  danger `#C0362C`.
* Contrast ≥ 4.5:1 for body text, ≥ 3:1 for large text and chart labels.
* Charts use a colour-blind-safe sequence; colour is never the only encoding.

## 5. Layout catalogue (implemented)

28 layouts are defined in `backend/app/presentation/layouts.py`. Each declares
slot geometry (`text`, `image`, `cards`, `table`, `chart`, `diagram`, `quote`,
`note`, `footer`) for 16:9 and 4:3, optional chrome, and content constraints.

| Group | Layouts |
| --- | --- |
| Opening and structure | `title`, `course_overview`, `agenda`, `section_divider`, `objectives`, `topic_intro` |
| Text and explanation | `concept`, `text_image`, `image_focus`, `two_column`, `cards`, `procedure` |
| Visual and technical | `process_flow`, `workflow`, `timeline`, `hierarchy`, `technical_diagram`, `chart`, `table` |
| Practice and assessment | `case_study`, `exercise`, `group_activity`, `quiz`, `assessment` |
| Closing | `takeaways`, `summary`, `references`, `closing` |

Composition fills the slots, then `slide_elements` stores the positioned result.
The same elements feed both renderers, so the PPTX stays editable and the PDF
matches it.

## 6. RTL rules

* Arabic decks set paragraph direction RTL and alignment right; bullets indent
  from the right; table columns mirror; arrows in diagrams flip horizontally.
* Mixed content: Latin identifiers keep LTR runs, numbers use Arabic-Indic digits
  only if the glossary says so — otherwise Western digits.
* Fonts are embedded in PDF export; PPTX relies on system fonts but declares a
  fallback chain.

## 7. Diagram generation

Diagrams are declarative specs (`nodes`, `edges`, `groups`) produced by
`diagrams.py`: flow, workflow, timeline, hierarchy, cycle and matrix. Both
renderers draw them as native shapes with theme colours, so labels stay editable
and translatable and nothing is rasterised. For RTL decks the x coordinates and
arrow directions are mirrored; Latin identifiers inside Arabic labels keep their
own run direction.

## 8. Quality rules

Enforced in Phase 5:

1. Text is fitted to its slot with a 12 pt floor; content that cannot fit raises
   a warning instead of overflowing.
2. Intentional layers are explicit; accidental text/element overlaps are
   detected during composition.
3. Every referenced image must exist, decode, and have non-zero dimensions.
4. Chart series must be numeric and match their categories; tables must be
   rectangular.
5. Direction is set per slide from its language (`ar` → RTL), including
   alignment, bullet indent and diagram mirroring.
6. PDF fonts are embedded; PPTX declares its font stack.

Phase 6 adds the standalone QA engine: contrast checks, answer-key validation,
cross-slide consistency and fix suggestions.
7. Slide numbers and footers present except on section dividers.
8. Every quiz answer matches its key; every reference has a URL or DOI.

## 9. PowerPoint generation

* PptxGenJS masters define theme fonts, colours and background.
* One master per language direction to avoid per-slide overrides.
* Speaker notes carry trainer notes with timing markers (`[10 min]`).
* Tables use native PPTX tables (not images) so they stay editable.
* Output is validated by reopening with python-pptx and asserting slide count,
  shape bounds and notes presence.
