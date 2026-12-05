/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export type ProviderKind = 'llama_cpp' | 'openai' | 'anthropic' | 'azure_openai' | 'custom';

export interface AIProviderList {
  items: AIProvider[];
}
export interface AIProvider {
  id: string;
  kind: ProviderKind;
  label: string;
  base_url?: string | null;
  default_model?: string | null;
  timeout_seconds: number;
  max_retries: number;
  enabled: boolean;
  has_credential: boolean;
  last_status: 'unknown' | 'ready' | 'unavailable' | 'error';
  last_status_message?: string | null;
  last_checked_at?: string | null;
  created_at: string;
  updated_at: string;
}
