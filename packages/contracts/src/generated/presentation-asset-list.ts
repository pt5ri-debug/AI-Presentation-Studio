/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface AssetList {
  items: Asset[];
  total: number;
}
export interface Asset {
  id: string;
  presentation_id: string;
  project_id: string;
  filename: string;
  mime_type: string;
  byte_size: number;
  width_px?: number | null;
  height_px?: number | null;
  source: 'user_upload' | 'verified_external' | 'ai_generated' | 'unverified';
  attribution?: string;
  license?: string;
  verification: 'verified' | 'user_provided' | 'ai_generated' | 'unverified';
  topic_id?: string | null;
  created_at: string;
  url?: string;
}
