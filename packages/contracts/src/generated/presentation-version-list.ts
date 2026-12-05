/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface VersionList {
  items: VersionRecord[];
  total: number;
}
export interface VersionRecord {
  id: string;
  presentation_id: string;
  version: number;
  description?: string;
  slide_count?: number;
  created_at: string;
}
