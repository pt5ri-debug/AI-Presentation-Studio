/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface ConsentRequest {
  scope?: 'cloud_generation';
  provider_id: string;
  project_id?: string | null;
  purpose: string;
  data_summary: string;
  granted?: boolean;
}
