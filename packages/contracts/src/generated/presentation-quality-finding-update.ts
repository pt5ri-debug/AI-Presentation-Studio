/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface QualityFindingUpdate {
  status: 'OPEN' | 'IN_PROGRESS' | 'RESOLVED' | 'REJECTED' | 'ACCEPTED_WITH_JUSTIFICATION';
  reviewer?: string;
  resolution_note?: string;
}
