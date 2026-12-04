/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface ProviderTestResult {
  provider_id: string;
  ok: boolean;
  status: 'unknown' | 'ready' | 'unavailable' | 'error';
  latency_ms?: number | null;
  model_count?: number;
  message?: string | null;
}
