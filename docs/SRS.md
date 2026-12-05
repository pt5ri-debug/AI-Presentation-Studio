# Software Requirements Specification — AI Presentation Studio

Version 0.1 · Phase 0 baseline

## 1. Purpose

Define the functional and non-functional requirements for a Windows desktop
application that turns a training brief into a complete, professional, multi-day
presentation package (slides, trainer notes, exercises, quizzes, references) with
AI assistance, while keeping all project data local unless the user opts in.

## 2. Scope

In scope: project management, curriculum planning, AI content generation with
local-first routing, presentation generation (PPTX/PDF), bilingual (Arabic/English)
authoring, quality checks, local storage, desktop packaging.

Out of scope for v1: collaborative editing, cloud sync, mobile clients, LMS
integration, live presentation delivery.

## 3. Actors

* **Trainer / instructional designer** — creates projects, reviews AI output.
* **Subject-matter reviewer** — validates technical accuracy.
* **Application administrator** — installs the app, configures AI providers.

## 4. Functional requirements

| ID | Requirement | Phase | Status |
| --- | --- | --- | --- |
| FR-1 | Create, list, open, edit, rename, duplicate and delete training projects with name, description, subject, audience, training level, presentation/interface language and duration in days; search and sort the list. | 0–1 | **Met (Phase 1)** |
| FR-2 | Multi-day training planner: per-day themes, sequencing, time budgets. | 2 | **Met (Phase 2)** |
| FR-3 | Topic and subtopic tree with ordering and coverage tracking. | 2 | **Met (Phase 2)** |
| FR-4 | AI content generation for outline, slide content and explanations with schema-validated output. | 3–4 | Engine met (Phase 3); content generators in Phase 4 |
| FR-5 | Scientific/technical research assistance with citation capture and user-visible sources. | 3 | Planned |
| FR-6 | Learning objectives (measurable, Bloom-aligned) per day and module. | 4 | Planned |
| FR-7 | Trainer notes: delivery guidance, timing, common questions, pitfalls. | 4 | Planned |
| FR-8 | Practical exercises with instructions, expected outcomes and solution outlines. | 4 | Planned |
| FR-9 | Quizzes and assessments with answer keys and model answers. | 4 | Planned |
| FR-10 | Visual and diagram generation (tables, process flows, concept maps) as vector or image assets. | 5 | Planned |
| FR-11 | Professional slide design: consistent theme, typography, spacing, RTL support. | 5 | Planned |
| FR-12 | PowerPoint generation (PptxGenJS) with speaker notes and embedded assets. | 5 | Planned |
| FR-13 | PDF export with fonts embedded and correct text direction. | 5–7 | Planned |
| FR-14 | Slide preview and editing before export. | 6 | Planned |
| FR-15 | Content and design QA: overflow, overlap, missing assets, contrast, RTL/LTR correctness. | 6 | Planned |
| FR-16 | Local project storage (SQLite + project assets) with migrations and backup/restore. | 0–2 | Partly (schema v2 + projects; assets and backup in Phase 2) |
| FR-17 | Hybrid AI provider management: local GGUF models through llama.cpp plus cloud adapters, per-task routing, health checks, consent gates. | 3 | **Met (Phase 3 / 3b)** |

## 5. Non-functional requirements

| ID | Requirement |
| --- | --- |
| NFR-1 | Target hardware: Windows 11, 16 GB RAM, Intel i7, integrated graphics. Idle backend RSS < 150 MB; no GPU requirement. |
| NFR-2 | UI must stay responsive: long operations run as background tasks with progress reporting and cancellation. |
| NFR-3 | One model loaded at a time for local inference; sequential job queue per provider. |
| NFR-4 | All project data stored locally; no network calls to AI providers without explicit per-project consent. |
| NFR-5 | API keys stored in the OS credential store or an encrypted local file; never logged. |
| NFR-6 | Bilingual UI and content: English LTR and Arabic RTL, including exported slides. |
| NFR-7 | Crash-safe storage: SQLite WAL, migrations applied transactionally, atomic file writes for assets. |
| NFR-8 | Every module has automated tests; CI runs lint, typecheck and tests. |
| NFR-9 | Backward-compatible data: schema version recorded per project; migrations are additive. |
| NFR-10 | Deterministic, schema-validated AI output; malformed model responses are rejected and retried, never executed. |

## 6. Phase 0 acceptance criteria (met)

1. Repository builds and runs on Node 20+ and Python 3.11+.
2. `npm run dev` launches backend + renderer + Electron shell.
3. Backend exposes health, meta and project endpoints protected by a local app token.
4. SQLite schema v1 applies through a migration runner with version tracking.
5. Shared TypeScript contracts are generated from backend schemas and drift-tested.
6. Renderer supports English LTR and Arabic RTL with identical key sets.
7. Desktop shell: context isolation, sandbox, no node integration, blocked
   navigation, denied permission requests, single-instance lock, backend lifecycle owned by main.
8. Automated tests: 62 backend, 20 desktop, 18 renderer, 2 contracts — all passing.
9. Documentation set exists: README, AGENTS, SRS, ARCHITECTURE, DATA_MODEL,
   AI_ROUTING, SLIDE_DESIGN, SECURITY, TEST_PLAN, ROADMAP.

## 6a. Phase 1 acceptance criteria (met)

1. The desktop application offers a dashboard (totals, last opened, recent
   projects), a project workspace and a settings screen.
2. Projects can be created, edited, renamed, duplicated, opened and deleted from
   the UI; deletion requires confirmation.
3. The project list supports server-side search (name, subject, description) and
   four sort orders, with pagination metadata.
4. Schema v2 stores name, description, subject, audience, training level,
   training days, presentation/interface language, location, status and
   timestamps; migration `0002` upgrades existing rows.
5. The interface is fully bilingual: English LTR and Arabic RTL, with identical
   key sets and no hard-coded strings in components.
6. Light, dark and system themes are available and persisted per user.
7. The native folder pickers (project folder and GGUF models folder) are the
   only filesystem surface exposed to the renderer, and they return a path
   string only.
8. Every screen handles loading, empty, error and offline states.
9. Automated tests: 87 backend, 37 desktop, 34 renderer, 2 contracts — all green.

## 6b. Phase 2 acceptance criteria (met)

1. A project owns any number of training plans; each plan carries a title,
   subject, audience, level, language, planned day count and daily hours.
2. Training days have working hours, dated scheduling, daily objectives and a
   summary; day numbering stays contiguous after reorder and delete.
3. Sessions are time-boxed inside their day, typed (lecture, practical,
   workshop, case study, discussion, assessment, review, break) and may carry
   trainer notes. Overlaps and out-of-hours sessions are rejected.
4. Topics and subtopics form a tree of up to six levels; parents must live in the
   same session, cycles are rejected, and subtopics follow their ancestor when it
   moves between sessions.
5. Learning objectives are attached to topics with a Bloom level, a measurable
   outcome, an assessment method and a priority.
6. Time allocation reports working, instructional, break and unallocated minutes
   per day plus utilisation; overbooking is reported, never silently accepted.
7. Validation reports ERROR/WARNING/VALID issues with targets; approval is
   refused while any ERROR remains, and incomplete plans can still be saved as
   drafts.
8. Every structural change appends a plan revision with a JSON snapshot;
   `expected_revision` rejects stale updates with 409.
9. Destructive deletes that would orphan children require `?confirm=true`.
10. Arabic and English content round-trips byte-for-byte, including topics,
    objectives and trainer notes.
11. Automated tests: 335 backend, 58 renderer — all green.

## 6c. Phase 5 acceptance criteria (met)

1. An approved content package can produce a presentation with a chosen theme,
   language and scope (program, day, session or topic).
2. Planning reports the estimated slide count, coverage of topics and explicit
   warnings; a slide budget trims optional visuals without dropping content.
3. Slides support 28 layouts and are editable: title, subtitle, bullets, notes
   and layout can change after generation.
4. Diagrams (flow, workflow, timeline, hierarchy, cycle, matrix), charts and
   markdown tables render as native, editable objects; charts accept only
   numeric data.
5. Images are uploaded, validated (PNG/JPEG/WebP, size and pixel limits), stored
   privately and attachable to topics.
6. Arabic decks set RTL direction, right alignment, mirrored diagram geometry
   and Arabic font fallbacks; mixed decks keep Latin identifiers LTR.
7. PPTX export contains editable text, tables, charts, shapes and speaker notes;
   PDF export embeds DejaVu fonts and validates with pypdf.
8. Slides can be reordered, duplicated, deleted, recomposed; versions are
   append-only and restorable; exports are recorded with filename and status.
9. The presentation screen lists decks per project, creates from a package,
   plans, generates, edits slides, manages images and versions, and downloads
   PPTX/PDF, in English and Arabic.
10. Automated tests: 335 backend and 58 renderer tests, all green; ruff and
    typecheck clean.

## 7. Final acceptance (Phase 7)

Generate a five-day training presentation with ≥50 slides containing scientific
content, objectives, trainer notes, examples, tables, diagrams, exercises,
quizzes with model answers, references and mixed Arabic/English content; export
PPTX and PDF; validate that there are no missing images, overlapping objects,
text overflow, broken fonts or incorrect text direction.
