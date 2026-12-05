/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface ContentApproval {
  id: string;
  package_id: string;
  version: number;
  decision: 'approved' | 'rejected' | 'revision_required';
  actor: string;
  notes: string;
  created_at: string;
}
