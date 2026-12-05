/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface OllamaStatus {
  base_url: string;
  reachable: boolean;
  version?: string | null;
  model_count?: number;
  models?: string[];
  latency_ms?: number | null;
  message?: string | null;
}
