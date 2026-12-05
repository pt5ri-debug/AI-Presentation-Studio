/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface ContentReferenceList {
  items: ContentReference[];
  total: number;
  unverified_count?: number;
}
export interface ContentReference {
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
  id: string;
  package_id: string;
  topic_id?: string | null;
  position: number;
  created_at: string;
  updated_at: string;
}
