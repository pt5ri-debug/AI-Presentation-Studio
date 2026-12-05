/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface ContentReferenceCreate {
  title: string;
  author?: string;
  publisher?: string;
  publication_date?: string;
  url?: string;
  access_date?: string;
  source_type?: 'book' | 'article' | 'standard' | 'website' | 'documentation' | 'video' | 'other';
  related_section?: string;
  notes?: string;
  verification_status?: 'verified' | 'user_provided' | 'ai_generated' | 'unverified';
  topic_id?: string | null;
  position?: number | null;
}
