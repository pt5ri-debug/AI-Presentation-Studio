/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface AISettingsUpdate {
  mode?: ('local_only' | 'cloud_only' | 'hybrid' | 'manual') | null;
  default_provider_id?: string | null;
  fallback_provider_id?: string | null;
  allow_cloud_fallback?: boolean | null;
  local_only_locked?: boolean | null;
  max_context_chars?: number | null;
  request_timeout_seconds?: number | null;
  locale?: ('en' | 'ar') | null;
  local_models_dir?: string | null;
  local_context_window?: number | null;
  local_gpu_layers?: number | null;
  local_threads?: number | null;
}
