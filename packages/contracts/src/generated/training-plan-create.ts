/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

/**
 * Payload for a new plan; the parent project comes from the URL.
 */
export interface TrainingPlanCreate {
  title: string;
  main_subject?: string;
  description?: string;
  target_audience?: string;
  training_level?: 'beginner' | 'intermediate' | 'advanced' | 'expert';
  training_language?: 'en' | 'ar' | 'mixed';
  total_training_days?: number;
  daily_training_hours?: number;
  prerequisites?: string;
  expected_outcomes?: string;
}
