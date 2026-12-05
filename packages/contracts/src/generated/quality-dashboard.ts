/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface QualityDashboard {
  presentation_id: string;
  project_id: string;
  project_name?: string;
  title: string;
  total_slides?: number;
  total_checks?: number;
  checks_passed?: number;
  checks_failed?: number;
  critical?: number;
  major?: number;
  minor?: number;
  suggestions?: number;
  resolved?: number;
  open?: number;
  stale?: number;
  overall_status?: 'passed' | 'warning' | 'failed' | 'not_reviewed' | 'stale';
  approval_status?: 'DRAFT' | 'UNDER_REVIEW' | 'CORRECTIONS_REQUIRED' | 'READY_FOR_APPROVAL' | 'APPROVED';
  current_version?: number;
  latest_run_id?: string | null;
  last_reviewed_at?: string | null;
  category_statuses?: QualityCategoryStatus[];
}
export interface QualityCategoryStatus {
  category: 'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity';
  status: 'passed' | 'warning' | 'failed' | 'not_reviewed' | 'stale';
  open_count?: number;
  critical?: number;
  major?: number;
  minor?: number;
  suggestion?: number;
}
