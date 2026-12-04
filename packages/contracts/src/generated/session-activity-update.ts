/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface SessionActivityUpdate {
  title?: string | null;
  kind?: ('lecture' | 'practical' | 'discussion' | 'assessment' | 'break') | null;
  duration_minutes?: number | null;
  description?: string | null;
}
