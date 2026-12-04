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

export interface AITaskList {
  items: AITask[];
  total: number;
}
export interface AITask {
  id: string;
  project_id?: string | null;
  task: TaskKind;
  mode: 'local_only' | 'cloud_only' | 'hybrid' | 'manual';
  provider_id?: string | null;
  model?: string | null;
  status: 'pending' | 'running' | 'completed' | 'failed' | 'cancelled' | 'timed_out';
  prompt_template_id?: string | null;
  prompt_version?: number | null;
  request_text: string;
  result_text?: string | null;
  result_json?: {
    [k: string]: unknown;
  } | null;
  error_code?: string | null;
  error_message?: string | null;
  timeout_seconds: number;
  attempts: number;
  max_attempts: number;
  created_at: string;
  started_at?: string | null;
  finished_at?: string | null;
  updated_at: string;
  runs?: AITaskRun[];
}
export interface AITaskRun {
  id: string;
  task_id: string;
  attempt: number;
  provider_id?: string | null;
  model?: string | null;
  status: 'pending' | 'running' | 'completed' | 'failed' | 'cancelled' | 'timed_out';
  started_at: string;
  finished_at?: string | null;
  latency_ms?: number | null;
  error_category?: string | null;
  error_message?: string | null;
}
