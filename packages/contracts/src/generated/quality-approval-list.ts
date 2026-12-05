/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface QualityApprovalList {
  items?: QualityApproval[];
  total?: number;
  exceptions?: QualityException[];
}
export interface QualityApproval {
  id: string;
  presentation_id: string;
  version: number;
  run_id?: string | null;
  decision: string;
  actor: string;
  notes?: string;
  created_at: string;
}
export interface QualityException {
  id: string;
  finding_id: string;
  approval_id: string;
  justification: string;
  actor: string;
  created_at: string;
}
