/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface QualityReviewRunList {
  items: QualityReviewRun[];
  total: number;
}
export interface QualityReviewRun {
  id: string;
  presentation_id: string;
  version?: number;
  scope: 'full' | 'slide' | 'element';
  status: 'queued' | 'running' | 'completed' | 'failed' | 'cancelled';
  categories?: ('content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity')[];
  slide_ids?: string[];
  element_ids?: string[];
  requested_by?: string;
  ai_requested?: boolean;
  ai_used?: boolean;
  checks_total?: number;
  checks_passed?: number;
  checks_failed?: number;
  critical_count?: number;
  major_count?: number;
  minor_count?: number;
  suggestion_count?: number;
  error?: string;
  started_at?: string | null;
  completed_at?: string | null;
  created_at: string;
}
