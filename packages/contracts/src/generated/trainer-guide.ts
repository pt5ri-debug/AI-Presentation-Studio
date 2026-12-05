/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface TrainerGuide {
  preparation?: string;
  /**
   * @maxItems 200
   */
  materials?: string[];
  opening?: string;
  /**
   * @maxItems 100
   */
  sequence?: SequenceItem[];
  /**
   * @maxItems 200
   */
  key_points?: string[];
  /**
   * @maxItems 200
   */
  suggested_explanations?: string[];
  /**
   * @maxItems 200
   */
  questions?: string[];
  /**
   * @maxItems 200
   */
  expected_responses?: string[];
  /**
   * @maxItems 200
   */
  misconceptions?: string[];
  demonstration?: string;
  facilitation?: string;
  time_management?: string;
  /**
   * @maxItems 200
   */
  transitions?: string[];
  /**
   * @maxItems 200
   */
  knowledge_checks?: string[];
  closing?: string;
  id: string;
  package_id: string;
  session_id: string;
  planned_minutes: number;
  status: 'draft' | 'generated' | 'edited' | 'approved';
  origin: 'ai' | 'manual';
  manually_edited: boolean;
  sequence_minutes?: number;
  fits_session?: boolean;
  created_at: string;
  updated_at: string;
}
export interface SequenceItem {
  minutes?: number;
  activity: string;
  notes?: string;
}
