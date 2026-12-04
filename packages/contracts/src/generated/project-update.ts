/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

/**
 * Partial update: only the supplied fields change, omitted fields keep their value.
 *
 * ``null`` is treated as "leave unchanged" so a rename cannot wipe a project.
 */
export interface ProjectUpdate {
  name?: string | null;
  description?: string | null;
  main_subject?: string | null;
  presentation_language?: ('en' | 'ar' | 'mixed') | null;
  interface_language?: ('en' | 'ar') | null;
  target_audience?: string | null;
  training_level?: ('beginner' | 'intermediate' | 'advanced' | 'expert') | null;
  training_days?: number | null;
  location?: string | null;
}
