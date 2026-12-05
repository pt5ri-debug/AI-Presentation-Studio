/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface QualityReportList {
  items?: QualityReportRecord[];
  total?: number;
}
export interface QualityReportRecord {
  id: string;
  presentation_id: string;
  run_id?: string | null;
  filename: string;
  byte_size?: number;
  created_at: string;
  url?: string;
}
