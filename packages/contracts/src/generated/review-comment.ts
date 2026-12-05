/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface ReviewComment {
  id: string;
  package_id: string;
  target_type: string;
  target_id?: string | null;
  body: string;
  author: string;
  resolved: boolean;
  created_at: string;
  resolved_at?: string | null;
}
