/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

/**
 * Payload accepted when creating a training project.
 */
export interface ProjectCreate {
  title: string;
  description?: string;
  language?: 'en' | 'ar';
  target_audience?: string;
  duration_days?: number;
}
