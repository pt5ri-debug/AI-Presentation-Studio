/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

/**
 * Payload accepted when creating a training project.
 */
export interface ProjectCreate {
  name: string;
  description?: string;
  main_subject?: string;
  presentation_language?: 'en' | 'ar' | 'mixed';
  interface_language?: 'en' | 'ar';
  target_audience?: string;
  training_level?: 'beginner' | 'intermediate' | 'advanced' | 'expert';
  training_days?: number;
  location?: string;
}
