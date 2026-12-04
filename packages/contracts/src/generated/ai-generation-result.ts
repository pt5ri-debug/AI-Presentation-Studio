/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface GenerationResult {
  text: string;
  provider_id: string;
  model: string;
  latency_ms: number;
  usage?: TokenUsage;
  cached?: boolean;
}
export interface TokenUsage {
  prompt_tokens?: number;
  completion_tokens?: number;
  total_tokens?: number;
}
