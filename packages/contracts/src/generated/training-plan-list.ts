/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface TrainingPlanList {
  items: TrainingPlanSummary[];
  total: number;
}
export interface TrainingPlanSummary {
  id: string;
  project_id: string;
  title: string;
  status: 'draft' | 'under_review' | 'approved';
  training_level: 'beginner' | 'intermediate' | 'advanced' | 'expert';
  training_language: 'en' | 'ar' | 'mixed';
  total_training_days: number;
  daily_training_hours: number;
  planned_total_minutes: number;
  day_count: number;
  session_count: number;
  revision: number;
  archived_at?: string | null;
  created_at: string;
  updated_at: string;
}
