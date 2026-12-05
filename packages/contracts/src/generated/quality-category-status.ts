/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface QualityCategoryStatus {
  category: 'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity';
  status: 'passed' | 'warning' | 'failed' | 'not_reviewed' | 'stale';
  open_count?: number;
  critical?: number;
  major?: number;
  minor?: number;
  suggestion?: number;
}
