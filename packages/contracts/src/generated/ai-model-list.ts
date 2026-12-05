/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface AIModelList {
  items: AIModel[];
}
export interface AIModel {
  id: string;
  provider_id: string;
  name: string;
  family?: string | null;
  parameter_size?: string | null;
  quantization?: string | null;
  size_bytes?: number | null;
  context_window?: number | null;
  capabilities?: ('chat' | 'json' | 'streaming' | 'vision' | 'tools')[];
  source: 'discovered' | 'manual';
  discovered_at: string;
}
