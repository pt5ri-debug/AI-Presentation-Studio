/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export type TaskKind =
  | 'outline'
  | 'content'
  | 'research'
  | 'objectives'
  | 'trainer_notes'
  | 'exercises'
  | 'quiz'
  | 'diagram'
  | 'qa_review'
  | 'translation';

export interface RoutingRuleList {
  items: RoutingRule[];
}
export interface RoutingRule {
  id: string;
  task: TaskKind;
  mode: 'local_only' | 'cloud_only' | 'hybrid' | 'manual';
  provider_id?: string | null;
  model?: string | null;
  priority: number;
  allow_fallback: boolean;
  max_context_chars?: number | null;
  enabled: boolean;
  updated_at: string;
}
