/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface ApprovalRequest {
  decision?: 'approved' | 'rejected' | 'revision_required';
  notes?: string;
  actor?: string;
  resolve_errors?: boolean;
}
