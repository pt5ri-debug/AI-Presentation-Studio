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

export interface GenerationRequest {
  task: TaskKind;
  prompt: string;
  system_prompt?: string | null;
  locale?: 'en' | 'ar';
  temperature?: number;
  max_tokens?: number;
  json_schema?: {
    [k: string]: unknown;
  } | null;
  request_id?: string | null;
}
