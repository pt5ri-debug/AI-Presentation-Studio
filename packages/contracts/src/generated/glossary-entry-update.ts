/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface GlossaryEntryUpdate {
  source_term?: string | null;
  preferred_term?: string | null;
  language?: ('en' | 'ar' | 'mixed') | null;
  case_sensitive?: boolean | null;
  notes?: string | null;
  active?: boolean | null;
}
