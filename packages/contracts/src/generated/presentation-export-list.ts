/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface ExportList {
  items: ExportRecord[];
  total: number;
}
export interface ExportRecord {
  id: string;
  presentation_id: string;
  kind: 'pptx' | 'pdf';
  filename: string;
  byte_size?: number;
  status: 'completed' | 'failed';
  error?: string;
  slide_count?: number;
  created_at: string;
  completed_at?: string | null;
  url?: string;
}
