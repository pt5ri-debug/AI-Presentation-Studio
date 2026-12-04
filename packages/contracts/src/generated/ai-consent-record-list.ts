/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface ConsentRecordList {
  items: ConsentRecord[];
}
export interface ConsentRecord {
  id: string;
  scope: 'cloud_generation';
  provider_id: string;
  project_id?: string | null;
  purpose: string;
  data_summary: string;
  granted: boolean;
  decided_at: string;
  revoked_at?: string | null;
  expires_at?: string | null;
}
