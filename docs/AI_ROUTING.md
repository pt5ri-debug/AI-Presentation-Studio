# AI Routing — AI Presentation Studio

## 1. Principles

1. **Local first.** GGUF models run in-process through llama.cpp on the user's
   machine and are the default provider.
2. **Explicit consent for cloud.** A project is local-only until the user enables a
   cloud provider for it; the consent is stored with the project and revocable.
3. **Structured output only.** Every AI call returns JSON validated against a
   Pydantic schema. Invalid output is rejected, repaired once, then reported —
   never executed and never partially written to the database.
4. **No arbitrary execution.** Model output is data. The app never runs shell
   commands, scripts or URLs suggested by a model.
5. **One heavy model at a time.** A per-provider semaphore serialises generation,
   and the native adapter caches only the active model so 16 GB machines do not
   swap.

## 2. Implementation map (Phase 3)

| Module | Responsibility |
| --- | --- |
| `app/ai/contracts.py` | `TaskKind`, `ProviderKind`, `GenerationRequest/Result`, `ProviderHealth`, `AIProvider` protocol |
| `app/ai/providers/base.py` | shared HTTP plumbing, capability defaults, `health()` |
| `app/ai/local_models.py` | recursive GGUF discovery, metadata, path confinement |
| `app/ai/providers/llama_cpp.py` | in-process llama.cpp loading, generation, streaming, model cache |
| `app/ai/providers/openai.py` | OpenAI-compatible `/models`, `/chat/completions`, JSON mode |
| `app/ai/registry.py` | builds an adapter from a stored provider row |
| `app/ai/router.py` | resolves task → provider, verifies capabilities, applies fallbacks |
| `app/ai/orchestrator.py` | prompt → provider call → JSON extraction → validation → repair |
| `app/ai/validator.py` | Pydantic validation, coercion report, error summarisation |
| `app/ai/jobs.py` | `AIJobRunner`: submit, run, retry, timeout, cancel, drain |
| `app/ai/consent.py` | consent records, scope checks, local-only lock |
| `app/ai/secrets.py` | `SecretStore` (keyring / memory), no plaintext fallback |
| `app/ai/prompts.py` | template rendering, locale selection, delimiter stripping |
| `app/ai/usage.py` | token/cost accounting per run |
| `app/services/ai.py` | use cases that the HTTP layer calls |
| `app/api/v1/routes/ai.py` | `/api/v1/ai/*` surface |

## 3. Contracts (implemented in Phase 0)

`backend/app/ai/contracts.py` defines:

* `TaskKind` — `outline`, `content`, `research`, `objectives`, `trainer_notes`,
  `exercises`, `quiz`, `diagram`, `qa_review`, `translation`.
* `ProviderKind` — `llama_cpp`, `openai`, `anthropic`, `azure_openai`, `custom`.
  The registry implements `llama_cpp` and `openai`; the other values are stored
  for forward compatibility and rejected with a clear error until an adapter
  exists.
* `GenerationRequest` — task, prompt, optional system prompt, locale (`en`/`ar`),
  temperature, max tokens, schema name.
* `GenerationResult` — text, parsed payload, token usage, provider/model, latency.
* `ProviderHealth` — reachable, model present, latency, detail.

The same shapes are exported to TypeScript, so the renderer can render progress
and diagnostics without duplicating definitions.

## 4. Routing matrix (implemented)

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

Routing rules are data, not code: rows in `ai_routing_rules` give each task a
provider preference list, and `AIRouter` walks it. `POST /api/v1/ai/tasks/preview`
returns the decision (provider, model, why, whether it leaves the device) without
calling a model, so the UI can explain a route before it happens.

Resolution order for one task:

1. `ai_user_preferences.mode` — `local_only` skips every cloud provider,
   `cloud_only` skips local ones, `manual` requires an explicit provider.
2. `local_only_locked` — when set, the run is refused unless a local provider
   exists, regardless of consent.
3. Task rule → ordered provider ids, filtered by `enabled` and health.
4. Capability check (`json`, `vision`, `streaming`) against the pinned model.
5. Fallback: the next provider in the list, but a cloud fallback also needs
   `allow_cloud_fallback` **and** an active consent record for the project.

## 5. Prompt and schema discipline

* System prompts are versioned files under `backend/app/ai/prompts/`.
* Each task declares its response schema; the router passes it to providers that
  support structured output and validates regardless.
* Locale is explicit in the request: Arabic prompts request Arabic output and the
  correct terminology; English prompts never silently produce Arabic.
* Long jobs are chunked (per day, per module) with idempotent job records so a
  crash resumes instead of duplicating content.

## 5a. Native GGUF lifecycle

* `GET /api/v1/ai/local/status` reports engine availability, the selected
  folder, discovered models, the selected model, loaded models and the engine
  settings.
* `POST /api/v1/ai/local/refresh` rescans the folder and updates the catalogue.
  Saving `local_models_dir` never scans or touches the filesystem, so choosing a
  large folder cannot block the settings request. The scan is bounded to 500
  models, ten levels, 50,000 entries and eight seconds.
* `AISettings.local_models_dir`, `local_context_window`, `local_gpu_layers` and
  `local_threads` persist the user's choice.
* The adapter resolves a model name inside the configured folder, rejects `..`
  segments and symlinks that escape it, then loads the file with
  `llama_cpp.Llama`. Only one model per engine configuration is cached.
* The package is optional. `engine_status()` imports it lazily, so the backend
  starts and cloud providers keep working without a compiler or native wheel.

## 6. Privacy controls

* The UI shows which provider handled each task and whether the content left the device.
* Cloud adapters refuse to run when the project has not recorded consent.
* Prompts are logged in redacted form (no user documents, no secrets).
* API keys live in the OS credential store via a `SecretStore` abstraction; the
  database only stores a reference.

## 7. Failure handling

| Failure | Behaviour |
| --- | --- |
| Provider unreachable | Health check marks it down, router falls back, UI explains |
| Model missing locally | Explain that the `.gguf` file is missing, keep the job queued |
| `llama-cpp-python` missing | Report `engine_available: false`; keep cloud modes usable |
| Invalid JSON | One repair attempt with the validation error, then fail the job |
| Local generation timeout | One-hour provider budget; not retried; the streaming loop stops and releases the model lock |
| Timeout / cancellation | Job marked cancelled or timed out, partial output discarded |
| Rate limit (cloud) | Exponential backoff with jitter, then fallback |

Error categories are stable strings (`provider_unavailable`, `model_missing`,
`invalid_json`, `validation_failed`, `timeout`, `cancelled`, `consent_required`,
`rate_limited`, `unauthorized`, `context_too_long`). Each failed attempt is
written to `ai_task_runs` with its category, message and latency, and the task's
`attempts`/`max_attempts` drive the retry decision in `AIJobRunner`.
