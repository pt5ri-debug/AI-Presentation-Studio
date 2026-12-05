-- Phase 7: native GGUF inference with llama-cpp-python.
-- Replaces the HTTP Ollama provider kind with an in-process llama.cpp engine and
-- stores the local model directory plus engine tuning on the AI settings row.

ALTER TABLE ai_user_preferences ADD COLUMN local_models_dir TEXT;
ALTER TABLE ai_user_preferences ADD COLUMN local_context_window INTEGER NOT NULL DEFAULT 8192
  CHECK (local_context_window >= 512);
ALTER TABLE ai_user_preferences ADD COLUMN local_gpu_layers INTEGER NOT NULL DEFAULT 0
  CHECK (local_gpu_layers >= 0);
ALTER TABLE ai_user_preferences ADD COLUMN local_threads INTEGER NOT NULL DEFAULT 0
  CHECK (local_threads >= 0);

CREATE TABLE ai_providers_new (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL CHECK (kind IN ('llama_cpp', 'openai', 'anthropic', 'azure_openai', 'custom')),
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

INSERT INTO ai_providers_new (
  id, kind, label, base_url, default_model, timeout_seconds, max_retries,
  enabled, credential_ref, has_credential, last_status, last_status_message,
  last_checked_at, created_at, updated_at
)
SELECT
  id,
  CASE kind WHEN 'ollama' THEN 'llama_cpp' ELSE kind END,
  CASE WHEN kind = 'ollama' THEN 'GGUF models (llama.cpp)' ELSE label END,
  CASE WHEN kind = 'ollama' THEN NULL ELSE base_url END,
  CASE WHEN kind = 'ollama' THEN NULL ELSE default_model END,
  CASE WHEN kind = 'ollama' THEN 600.0 ELSE timeout_seconds END,
  CASE WHEN kind = 'ollama' THEN 0 ELSE max_retries END,
  enabled,
  credential_ref,
  has_credential,
  last_status,
  last_status_message,
  last_checked_at,
  created_at,
  updated_at
FROM ai_providers;

DROP TABLE ai_providers;
ALTER TABLE ai_providers_new RENAME TO ai_providers;

-- Ollama model names are not GGUF paths. The next scan rebuilds this catalogue.
DELETE FROM ai_models
WHERE provider_id IN (SELECT id FROM ai_providers WHERE kind = 'llama_cpp');
