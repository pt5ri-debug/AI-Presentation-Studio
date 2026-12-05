/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface QualityReportPreview {
  presentation_id: string;
  title: string;
  project_name?: string;
  generated_at: string;
  review_run_id?: string | null;
  review_date?: string | null;
  version?: number;
  scope?: 'full' | 'slide' | 'element';
  checks_performed?: string[];
  overall_result?: 'passed' | 'warning' | 'failed' | 'not_reviewed' | 'stale';
  findings_summary?: {
    [k: string]: number;
  };
  severity_distribution?: {
    [k: string]: number;
  };
  category_distribution?: {
    [k: string]: number;
  };
  findings?: QualityFinding[];
  resolved_findings?: QualityFinding[];
  unresolved_findings?: QualityFinding[];
  exceptions?: QualityException[];
  approval_status?: 'DRAFT' | 'UNDER_REVIEW' | 'CORRECTIONS_REQUIRED' | 'READY_FOR_APPROVAL' | 'APPROVED';
  reviewer?: string;
}
export interface QualityFinding {
  id: string;
  presentation_id: string;
  slide_id?: string | null;
  element_id?: string | null;
  code: string;
  category: 'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity';
  severity: 'CRITICAL' | 'MAJOR' | 'MINOR' | 'SUGGESTION';
  title: string;
  description?: string;
  reason?: string;
  recommendation?: string;
  detection_method?: 'deterministic' | 'ai_assisted' | 'manual';
  confidence?: 'verified' | 'probable' | 'suggestion';
  status?: 'OPEN' | 'IN_PROGRESS' | 'RESOLVED' | 'REJECTED' | 'ACCEPTED_WITH_JUSTIFICATION';
  fingerprint: string;
  source?: 'deterministic' | 'ai_assisted';
  first_seen_run_id?: string | null;
  last_seen_run_id?: string | null;
  stale?: boolean;
  stale_since?: string | null;
  reviewer?: string;
  resolution_note?: string;
  resolved_at?: string | null;
  created_at: string;
  updated_at: string;
}
export interface QualityException {
  id: string;
  finding_id: string;
  approval_id: string;
  justification: string;
  actor: string;
  created_at: string;
}
