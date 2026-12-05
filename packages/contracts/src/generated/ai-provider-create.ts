/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export type ProviderKind = 'llama_cpp' | 'openai' | 'anthropic' | 'azure_openai' | 'custom';

export interface AIProviderCreate {
  id?: string | null;
  kind: ProviderKind;
  label: string;
  base_url?: string | null;
  default_model?: string | null;
  timeout_seconds?: number;
  max_retries?: number;
  enabled?: boolean;
  api_key?: string | null;
}
