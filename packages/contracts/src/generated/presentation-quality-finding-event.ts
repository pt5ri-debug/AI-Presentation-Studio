/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface QualityFindingEvent {
  id: string;
  finding_id: string;
  run_id?: string | null;
  action: string;
  from_status?: ('OPEN' | 'IN_PROGRESS' | 'RESOLVED' | 'REJECTED' | 'ACCEPTED_WITH_JUSTIFICATION') | null;
  to_status?: ('OPEN' | 'IN_PROGRESS' | 'RESOLVED' | 'REJECTED' | 'ACCEPTED_WITH_JUSTIFICATION') | null;
  note?: string;
  actor?: string;
  created_at: string;
}
