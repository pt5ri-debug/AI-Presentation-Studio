/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface ContentReferenceUpdate {
  title?: string | null;
  author?: string | null;
  publisher?: string | null;
  publication_date?: string | null;
  url?: string | null;
  access_date?: string | null;
  source_type?: ('book' | 'article' | 'standard' | 'website' | 'documentation' | 'video' | 'other') | null;
  related_section?: string | null;
  notes?: string | null;
  verification_status?: ('verified' | 'user_provided' | 'ai_generated' | 'unverified') | null;
  topic_id?: string | null;
  position?: number | null;
}
