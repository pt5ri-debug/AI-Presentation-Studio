/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface UsageRecord {
  id: string;
  task_id?: string | null;
  project_id?: string | null;
  provider_id?: string | null;
  provider_kind?: string | null;
  model?: string | null;
  task: string;
  started_at: string;
  finished_at?: string | null;
  prompt_tokens?: number | null;
  completion_tokens?: number | null;
  total_tokens?: number | null;
  usage_source: 'measured' | 'estimated' | 'unavailable';
  estimated_cost_usd?: number | null;
  cost_source: 'pricing_table' | 'none';
  success: boolean;
  error_category?: string | null;
}
