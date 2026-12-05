/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface QualityReadiness {
  presentation_id: string;
  status: 'DRAFT' | 'UNDER_REVIEW' | 'CORRECTIONS_REQUIRED' | 'READY_FOR_APPROVAL' | 'APPROVED';
  can_submit?: boolean;
  can_approve?: boolean;
  current_version?: number;
  latest_run_id?: string | null;
  latest_run_version?: number | null;
  blocking_finding_ids?: string[];
  reasons?: string[];
  stale?: boolean;
}
