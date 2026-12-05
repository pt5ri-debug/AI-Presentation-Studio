/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface GenerationStartRequest {
  scope?:
    'program' | 'day' | 'session' | 'topic' | 'section' | 'guide' | 'learner_materials' | 'assessment' | 'objectives';
  scope_id?: string | null;
  depth?: ('concise' | 'standard' | 'detailed' | 'comprehensive') | null;
  /**
   * @maxItems 50
   */
  regenerate_sections?: string[];
  force?: boolean;
  mode?: ('local_only' | 'cloud_only' | 'hybrid' | 'manual') | null;
  provider_id?: string | null;
  model?: string | null;
}
