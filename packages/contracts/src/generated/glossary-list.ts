/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface GlossaryList {
  items?: GlossaryEntry[];
  total?: number;
}
export interface GlossaryEntry {
  id: string;
  project_id: string;
  source_term: string;
  preferred_term: string;
  language: 'en' | 'ar' | 'mixed';
  case_sensitive: boolean;
  notes: string;
  active: boolean;
  created_at: string;
  updated_at: string;
}
