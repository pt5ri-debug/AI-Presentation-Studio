/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface GenerationJob {
  id: string;
  package_id: string;
  scope:
    'program' | 'day' | 'session' | 'topic' | 'section' | 'guide' | 'learner_materials' | 'assessment' | 'objectives';
  scope_id?: string | null;
  depth: 'concise' | 'standard' | 'detailed' | 'comprehensive';
  status: 'queued' | 'running' | 'completed' | 'failed' | 'cancelled';
  progress: number;
  message: string;
  options?: {
    [k: string]: unknown;
  };
  ai_task_id?: string | null;
  result_summary?: string;
  error_code?: string | null;
  error_message?: string | null;
  created_at: string;
  started_at?: string | null;
  finished_at?: string | null;
  updated_at: string;
}
