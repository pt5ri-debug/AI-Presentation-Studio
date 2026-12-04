# AI Routing — AI Presentation Studio

## 1. Principles

1. **Local first.** Ollama on the user's machine is the default provider.
2. **Explicit consent for cloud.** A project is local-only until the user enables a
   cloud provider for it; the consent is stored with the project and revocable.
3. **Structured output only.** Every AI call returns JSON validated against a
   Pydantic schema. Invalid output is rejected, repaired once, then reported —
   never executed and never partially written to the database.
4. **No arbitrary execution.** Model output is data. The app never runs shell
   commands, scripts or URLs suggested by a model.
5. **One heavy model at a time.** A per-provider semaphore serialises generation
   so 16 GB machines do not swap.

## 2. Contracts (implemented in Phase 0)

`backend/app/ai/contracts.py` defines:

* `TaskKind` — `outline`, `content`, `research`, `objectives`, `trainer_notes`,
  `exercises`, `quiz`, `diagram`, `qa_review`, `translation`.
* `ProviderKind` — `ollama`, `openai_compatible`, `azure_openai`, `anthropic`.
* `GenerationRequest` — task, prompt, optional system prompt, locale (`en`/`ar`),
  temperature, max tokens, schema name.
* `GenerationResult` — text, parsed payload, token usage, provider/model, latency.
* `ProviderHealth` — reachable, model present, latency, detail.

The same shapes are exported to TypeScript, so the renderer can render progress
and diagnostics without duplicating definitions.

## 3. Routing matrix (Phase 3 target)

| Task | Default provider | Fallback | Notes |
| --- | --- | --- | --- |
| Outline / day planning | Local (mid-size model) | Cloud | Structure matters more than prose |
| Slide content | Local (mid-size) | Cloud | Batched per module; cancellable |
| Objectives | Local (small) | Cloud | Short, schema-constrained |
| Trainer notes | Local (mid-size) | Cloud | Depends on final slide content |
| Exercises | Local (mid-size) | Cloud | Needs solution outline |
| Quiz + answers | Local (mid-size) | Cloud | Answer key validated separately |
| Research / citations | Cloud (opt-in) | Local | Requires sources; never invents references |
| Diagram spec | Local (small) | — | Emits a declarative diagram spec, not images |
| QA review | Local (small) | — | Deterministic rules first, model second |
| Translation (ar↔en) | Local | Cloud | Preserves terminology glossary |

Routing rules are data, not code: a task → provider preference list resolved by
`AIRouter`, with per-project overrides.

## 4. Prompt and schema discipline

* System prompts are versioned files under `backend/app/ai/prompts/`.
* Each task declares its response schema; the router passes it to providers that
  support structured output and validates regardless.
* Locale is explicit in the request: Arabic prompts request Arabic output and the
  correct terminology; English prompts never silently produce Arabic.
* Long jobs are chunked (per day, per module) with idempotent job records so a
  crash resumes instead of duplicating content.

## 5. Privacy controls

* The UI shows which provider handled each task and whether the content left the device.
* Cloud adapters refuse to run when the project has not recorded consent.
* Prompts are logged in redacted form (no user documents, no secrets).
* API keys live in the OS credential store via a `SecretStore` abstraction; the
  database only stores a reference.

## 6. Failure handling

| Failure | Behaviour |
| --- | --- |
| Provider unreachable | Health check marks it down, router falls back, UI explains |
| Model missing locally | Offer `ollama pull`, keep job queued |
| Invalid JSON | One repair attempt with the validation error, then fail the job |
| Timeout / cancellation | Job marked cancelled, partial output discarded |
| Rate limit (cloud) | Exponential backoff with jitter, then fallback |
