/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface PlanAllocation {
  total_working_minutes: number;
  instructional_minutes: number;
  break_minutes: number;
  unallocated_minutes: number;
  planned_total_minutes: number;
  utilization_percent: number;
  overbooked: boolean;
  days?: DayAllocation[];
}
export interface DayAllocation {
  day_id: string;
  day_number: number;
  start_time: string;
  end_time: string;
  working_minutes: number;
  instructional_minutes: number;
  break_minutes: number;
  unallocated_minutes: number;
  overbooked_minutes: number;
  utilization_percent: number;
  conflicts?: string[];
}
