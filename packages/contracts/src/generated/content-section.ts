/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface ContentSection {
  id: string;
  topic_content_id: string;
  section_type: string;
  heading: string;
  body: string;
  position: number;
  origin: 'ai' | 'manual';
  manually_edited: boolean;
  created_at: string;
  updated_at: string;
}
