/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface TopicUpdate {
  title?: string | null;
  description?: string | null;
  parent_id?: string | null;
  estimated_minutes?: number | null;
  is_flexible?: boolean | null;
  difficulty?: ('beginner' | 'intermediate' | 'advanced' | 'expert') | null;
  priority?: ('low' | 'normal' | 'high' | 'critical') | null;
  prerequisites?: string | null;
  trainer_notes?: string | null;
  completion_status?: ('not_started' | 'in_progress' | 'complete') | null;
}
