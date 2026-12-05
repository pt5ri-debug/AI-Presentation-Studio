/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface QualityFindingList {
  items?: QualityFinding[];
  total?: number;
  severity_counts?: {
    [k: string]: number;
  };
  status_counts?: {
    [k: string]: number;
  };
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
