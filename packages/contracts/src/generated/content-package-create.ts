/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface ContentPackageCreate {
  plan_id: string;
  title?: string | null;
  description?: string | null;
  language?: ('en' | 'ar' | 'mixed') | null;
  training_level?: ('beginner' | 'intermediate' | 'advanced' | 'expert') | null;
  target_audience?: string | null;
  content_depth?: ('concise' | 'standard' | 'detailed' | 'comprehensive') | null;
}
