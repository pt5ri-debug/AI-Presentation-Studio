/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface LearningObjectiveCreate {
  description: string;
  measurable_outcome?: string;
  bloom_level?: 'remember' | 'understand' | 'apply' | 'analyze' | 'evaluate' | 'create';
  assessment_method?: string;
  priority?: 'low' | 'normal' | 'high' | 'critical';
  position?: number | null;
}
