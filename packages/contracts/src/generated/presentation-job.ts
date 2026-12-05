/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface JobRecord {
  id: string;
  presentation_id: string;
  kind: 'plan' | 'generate' | 'export';
  status: 'queued' | 'running' | 'completed' | 'failed' | 'cancelled';
  progress?: number;
  message?: string;
  created_at: string;
  updated_at: string;
  completed_at?: string | null;
}
