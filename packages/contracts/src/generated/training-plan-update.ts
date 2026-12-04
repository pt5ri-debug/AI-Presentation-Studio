/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

/**
 * Partial update. ``expected_revision`` enables optimistic concurrency.
 */
export interface TrainingPlanUpdate {
  title?: string | null;
  main_subject?: string | null;
  description?: string | null;
  target_audience?: string | null;
  training_level?: ('beginner' | 'intermediate' | 'advanced' | 'expert') | null;
  training_language?: ('en' | 'ar' | 'mixed') | null;
  total_training_days?: number | null;
  daily_training_hours?: number | null;
  prerequisites?: string | null;
  expected_outcomes?: string | null;
  status?: ('draft' | 'under_review' | 'approved') | null;
  expected_revision?: number | null;
}
