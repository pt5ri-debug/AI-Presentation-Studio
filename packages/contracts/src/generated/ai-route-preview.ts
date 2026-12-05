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
export type ProviderKind = 'llama_cpp' | 'openai' | 'anthropic' | 'azure_openai' | 'custom';

/**
 * What the router would do for a task, without running anything.
 */
export interface RoutePreview {
  task: TaskKind;
  mode: 'local_only' | 'cloud_only' | 'hybrid' | 'manual';
  provider_id?: string | null;
  provider_kind?: ProviderKind | null;
  model?: string | null;
  requires_consent?: boolean;
  consent_granted?: boolean;
  reason?: string | null;
}
