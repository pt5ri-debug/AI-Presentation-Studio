/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface AISettings {
  mode: 'local_only' | 'cloud_only' | 'hybrid' | 'manual';
  default_provider_id?: string | null;
  fallback_provider_id?: string | null;
  allow_cloud_fallback: boolean;
  local_only_locked: boolean;
  max_context_chars: number;
  request_timeout_seconds: number;
  locale: 'en' | 'ar';
  updated_at: string;
}
