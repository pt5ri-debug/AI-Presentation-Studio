/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export type ProviderKind = 'llama_cpp' | 'openai' | 'anthropic' | 'azure_openai' | 'custom';

/**
 * Persisted provider configuration. Secrets live in the OS keychain only.
 */
export interface ProviderConfig {
  id: string;
  kind: ProviderKind;
  label: string;
  model: string;
  base_url?: string | null;
  role?: 'reasoning' | 'writing' | 'vision' | 'fast';
  api_key_ref?: string | null;
  timeout_seconds?: number;
  max_retries?: number;
  enabled?: boolean;
}
