/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface ProviderHealth {
  provider_id: string;
  available: boolean;
  model?: string | null;
  model_count?: number | null;
  latency_ms?: number | null;
  error?: string | null;
}
