/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface QualityReport {
  package_id: string;
  run_id: string;
  level: 'valid' | 'warning' | 'error';
  findings?: QualityFinding[];
  error_count?: number;
  warning_count?: number;
  suggestion_count?: number;
  passed_count?: number;
  blocking?: boolean;
}
export interface QualityFinding {
  id: string;
  package_id: string;
  run_id: string;
  level: 'error' | 'warning' | 'suggestion' | 'passed';
  code: string;
  message: string;
  target_type?: string;
  target_id?: string | null;
  reason?: string;
  suggestion?: string;
  resolved?: boolean;
  resolved_at?: string | null;
  created_at: string;
}
