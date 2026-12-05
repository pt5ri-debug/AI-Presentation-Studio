/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface LearnerMaterialUpdate {
  notes?: string | null;
  summaries?: string[] | null;
  definitions?: string[] | null;
  examples?: string[] | null;
  exercises?: string[] | null;
  reference_list?: string[] | null;
  practice_questions?: string[] | null;
  note_areas?: string | null;
  visibility?: ('trainer' | 'learner' | 'both') | null;
  include_answers?: boolean | null;
}
