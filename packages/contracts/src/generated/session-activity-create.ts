/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface SessionActivityCreate {
  title: string;
  kind?: 'lecture' | 'practical' | 'discussion' | 'assessment' | 'break';
  duration_minutes?: number;
  description?: string;
  position?: number | null;
}
