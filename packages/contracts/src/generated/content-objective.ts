/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface ContentObjective {
  description: string;
  measurable_action?: string;
  bloom_level?: 'remember' | 'understand' | 'apply' | 'analyze' | 'evaluate' | 'create';
  assessment_method?: string;
  priority?: 'low' | 'normal' | 'high' | 'critical';
  status?: 'proposed' | 'approved' | 'rejected';
  id: string;
  package_id: string;
  topic_id: string;
  source_objective_id?: string | null;
  position: number;
  created_at: string;
  updated_at: string;
}
