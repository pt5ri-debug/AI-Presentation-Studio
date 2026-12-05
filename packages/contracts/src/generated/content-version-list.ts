/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface ContentVersionList {
  items: ContentVersion[];
  total: number;
}
export interface ContentVersion {
  id: string;
  package_id: string;
  version: number;
  scope: string;
  scope_id?: string | null;
  change_summary: string;
  created_by: string;
  created_at: string;
}
