/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface ValidationReport {
  level: 'valid' | 'warning' | 'error';
  issues?: ValidationIssue[];
  error_count?: number;
  warning_count?: number;
}
export interface ValidationIssue {
  level: 'valid' | 'warning' | 'error';
  code: string;
  message: string;
  path?: string;
  target_type?: string;
  target_id?: string | null;
}
