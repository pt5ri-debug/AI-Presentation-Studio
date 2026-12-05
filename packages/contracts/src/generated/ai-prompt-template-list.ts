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

export interface PromptTemplateList {
  items: PromptTemplate[];
}
export interface PromptTemplate {
  id: string;
  key: string;
  task: TaskKind;
  locale: 'en' | 'ar';
  label: string;
  description?: string | null;
  active_version: number;
  version: PromptVersion;
  created_at: string;
  updated_at: string;
}
export interface PromptVersion {
  id: string;
  template_id: string;
  version: number;
  system_prompt: string;
  user_template: string;
  response_schema?: {
    [k: string]: unknown;
  } | null;
  notes?: string | null;
  created_at: string;
}
