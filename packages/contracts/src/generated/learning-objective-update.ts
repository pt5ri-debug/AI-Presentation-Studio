/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface LearningObjectiveUpdate {
  description?: string | null;
  measurable_outcome?: string | null;
  bloom_level?: ('remember' | 'understand' | 'apply' | 'analyze' | 'evaluate' | 'create') | null;
  assessment_method?: string | null;
  priority?: ('low' | 'normal' | 'high' | 'critical') | null;
  position?: number | null;
}
