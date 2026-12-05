/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface LearnerMaterial {
  notes?: string;
  /**
   * @maxItems 200
   */
  summaries?: string[];
  /**
   * @maxItems 200
   */
  definitions?: string[];
  /**
   * @maxItems 200
   */
  examples?: string[];
  /**
   * @maxItems 200
   */
  exercises?: string[];
  /**
   * @maxItems 200
   */
  reference_list?: string[];
  /**
   * @maxItems 200
   */
  practice_questions?: string[];
  note_areas?: string;
  visibility?: 'trainer' | 'learner' | 'both';
  include_answers?: boolean;
  id: string;
  package_id: string;
  session_id: string;
  status: 'draft' | 'generated' | 'edited' | 'approved';
  origin: 'ai' | 'manual';
  manually_edited: boolean;
  created_at: string;
  updated_at: string;
}
