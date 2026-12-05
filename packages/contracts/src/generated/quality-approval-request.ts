/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface QualityApprovalRequest {
  decision: 'submit' | 'approve' | 'reject' | 'revision_required';
  actor?: string;
  notes?: string;
  /**
   * @maxItems 200
   */
  exceptions?: QualityExceptionInput[];
  acknowledge_minor?: boolean;
}
export interface QualityExceptionInput {
  finding_id: string;
  justification: string;
}
