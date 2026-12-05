/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface GlossaryEntryCreate {
  project_id: string;
  source_term: string;
  preferred_term: string;
  language?: 'en' | 'ar' | 'mixed';
  case_sensitive?: boolean;
  notes?: string;
  active?: boolean;
}
