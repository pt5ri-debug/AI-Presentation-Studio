/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface TrainingDayCreate {
  day_number: number;
  scheduled_date?: string | null;
  start_time?: string;
  end_time?: string;
  objectives?: string;
  summary?: string;
  position?: number | null;
}
