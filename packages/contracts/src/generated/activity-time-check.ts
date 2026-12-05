/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface ActivityTimeCheck {
  session_id: string;
  session_minutes: number;
  activity_minutes: number;
  overallocated: boolean;
  overallocated_minutes?: number;
}
