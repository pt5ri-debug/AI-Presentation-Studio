-- Phase 3: AI intelligence engine.
-- Providers keep non-secret metadata only; API keys live in the OS credential store
-- and are referenced through credential_ref.

CREATE TABLE ai_providers (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL CHECK (kind IN ('ollama', 'openai', 'anthropic', 'azure_openai', 'custom')),
  label TEXT NOT NULL,
  base_url TEXT,
  default_model TEXT,
  timeout_seconds REAL NOT NULL DEFAULT 120.0 CHECK (timeout_seconds > 0),
  max_retries INTEGER NOT NULL DEFAULT 2 CHECK (max_retries >= 0 AND max_retries <= 5),
  enabled INTEGER NOT NULL DEFAULT 1,
  credential_ref TEXT,
  has_credential INTEGER NOT NULL DEFAULT 0,
  last_status TEXT NOT NULL DEFAULT 'unknown'
    CHECK (last_status IN ('unknown', 'ready', 'unavailable', 'error')),
  last_status_message TEXT,
  last_checked_at TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE ai_models (
  id TEXT PRIMARY KEY,
  provider_id TEXT NOT NULL REFERENCES ai_providers(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  family TEXT,
  parameter_size TEXT,
  quantization TEXT,
  size_bytes INTEGER,
  context_window INTEGER,
  capabilities TEXT NOT NULL DEFAULT '[]',
  source TEXT NOT NULL DEFAULT 'discovered' CHECK (source IN ('discovered', 'manual')),
  discovered_at TEXT NOT NULL,
  UNIQUE (provider_id, name)
);

CREATE TABLE ai_prompt_templates (
  id TEXT PRIMARY KEY,
  key TEXT NOT NULL,
  task TEXT NOT NULL,
  locale TEXT NOT NULL CHECK (locale IN ('en', 'ar')),
  label TEXT NOT NULL,
  description TEXT,
  active_version INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE (key, locale)
);

CREATE TABLE ai_prompt_versions (
  id TEXT PRIMARY KEY,
  template_id TEXT NOT NULL REFERENCES ai_prompt_templates(id) ON DELETE CASCADE,
  version INTEGER NOT NULL CHECK (version >= 1),
  system_prompt TEXT NOT NULL,
  user_template TEXT NOT NULL,
  response_schema TEXT,
  notes TEXT,
  created_at TEXT NOT NULL,
  UNIQUE (template_id, version)
);

CREATE TABLE ai_routing_rules (
  id TEXT PRIMARY KEY,
  task TEXT NOT NULL,
  mode TEXT NOT NULL CHECK (mode IN ('local_only', 'cloud_only', 'hybrid', 'manual')),
  provider_id TEXT REFERENCES ai_providers(id) ON DELETE SET NULL,
  model TEXT,
  priority INTEGER NOT NULL DEFAULT 0,
  allow_fallback INTEGER NOT NULL DEFAULT 0,
  max_context_chars INTEGER,
  enabled INTEGER NOT NULL DEFAULT 1,
  updated_at TEXT NOT NULL,
  UNIQUE (task, mode)
);

CREATE TABLE ai_user_preferences (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  mode TEXT NOT NULL DEFAULT 'local_only'
    CHECK (mode IN ('local_only', 'cloud_only', 'hybrid', 'manual')),
  default_provider_id TEXT REFERENCES ai_providers(id) ON DELETE SET NULL,
  fallback_provider_id TEXT REFERENCES ai_providers(id) ON DELETE SET NULL,
  allow_cloud_fallback INTEGER NOT NULL DEFAULT 0,
  local_only_locked INTEGER NOT NULL DEFAULT 0,
  max_context_chars INTEGER NOT NULL DEFAULT 24000 CHECK (max_context_chars > 0),
  request_timeout_seconds REAL NOT NULL DEFAULT 120.0 CHECK (request_timeout_seconds > 0),
  locale TEXT NOT NULL DEFAULT 'en' CHECK (locale IN ('en', 'ar')),
  updated_at TEXT NOT NULL
);

CREATE TABLE ai_consent_records (
  id TEXT PRIMARY KEY,
  scope TEXT NOT NULL CHECK (scope IN ('cloud_generation')),
  provider_id TEXT NOT NULL REFERENCES ai_providers(id) ON DELETE CASCADE,
  project_id TEXT REFERENCES projects(id) ON DELETE CASCADE,
  purpose TEXT NOT NULL,
  data_summary TEXT NOT NULL,
  granted INTEGER NOT NULL,
  decided_at TEXT NOT NULL,
  revoked_at TEXT,
  expires_at TEXT
);

CREATE TABLE ai_tasks (
  id TEXT PRIMARY KEY,
  project_id TEXT REFERENCES projects(id) ON DELETE CASCADE,
  task TEXT NOT NULL,
  mode TEXT NOT NULL,
  provider_id TEXT,
  model TEXT,
  status TEXT NOT NULL
    CHECK (status IN ('pending', 'running', 'completed', 'failed', 'cancelled', 'timed_out')),
  prompt_template_id TEXT,
  prompt_version INTEGER,
  idempotency_key TEXT UNIQUE,
  request_json TEXT NOT NULL,
  result_text TEXT,
  result_json TEXT,
  error_code TEXT,
  error_message TEXT,
  timeout_seconds REAL NOT NULL,
  attempts INTEGER NOT NULL DEFAULT 0,
  max_attempts INTEGER NOT NULL DEFAULT 2,
  created_at TEXT NOT NULL,
  started_at TEXT,
  finished_at TEXT,
  updated_at TEXT NOT NULL
);

CREATE TABLE ai_task_runs (
  id TEXT PRIMARY KEY,
  task_id TEXT NOT NULL REFERENCES ai_tasks(id) ON DELETE CASCADE,
  attempt INTEGER NOT NULL CHECK (attempt >= 1),
  provider_id TEXT,
  model TEXT,
  status TEXT NOT NULL,
  started_at TEXT NOT NULL,
  finished_at TEXT,
  latency_ms INTEGER,
  error_category TEXT,
  error_message TEXT,
  UNIQUE (task_id, attempt)
);

CREATE TABLE ai_usage_records (
  id TEXT PRIMARY KEY,
  task_id TEXT REFERENCES ai_tasks(id) ON DELETE SET NULL,
  project_id TEXT REFERENCES projects(id) ON DELETE SET NULL,
  provider_id TEXT,
  provider_kind TEXT,
  model TEXT,
  task TEXT NOT NULL,
  started_at TEXT NOT NULL,
  finished_at TEXT,
  prompt_tokens INTEGER,
  completion_tokens INTEGER,
  total_tokens INTEGER,
  usage_source TEXT NOT NULL DEFAULT 'unavailable'
    CHECK (usage_source IN ('measured', 'estimated', 'unavailable')),
  estimated_cost_usd REAL,
  cost_source TEXT NOT NULL DEFAULT 'none' CHECK (cost_source IN ('pricing_table', 'none')),
  success INTEGER NOT NULL,
  error_category TEXT
);

CREATE INDEX idx_ai_models_provider ON ai_models (provider_id);

CREATE INDEX idx_ai_prompt_versions_template ON ai_prompt_versions (template_id, version);

CREATE INDEX idx_ai_consent_provider ON ai_consent_records (provider_id, project_id, granted);

CREATE INDEX idx_ai_tasks_status ON ai_tasks (status, created_at);

CREATE INDEX idx_ai_tasks_project ON ai_tasks (project_id, created_at);

CREATE INDEX idx_ai_task_runs_task ON ai_task_runs (task_id, attempt);

CREATE INDEX idx_ai_usage_started ON ai_usage_records (started_at);

CREATE INDEX idx_ai_usage_provider ON ai_usage_records (provider_id, started_at);

INSERT INTO ai_user_preferences (id, mode, local_only_locked, updated_at)
VALUES (1, 'local_only', 0, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));
