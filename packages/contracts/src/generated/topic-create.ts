/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface TopicCreate {
  title: string;
  description?: string;
  parent_id?: string | null;
  estimated_minutes?: number;
  is_flexible?: boolean;
  difficulty?: 'beginner' | 'intermediate' | 'advanced' | 'expert';
  priority?: 'low' | 'normal' | 'high' | 'critical';
  prerequisites?: string;
  trainer_notes?: string;
  completion_status?: 'not_started' | 'in_progress' | 'complete';
  position?: number | null;
}
