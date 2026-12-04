/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface PlanRevisionList {
  items: PlanRevision[];
  total: number;
}
export interface PlanRevision {
  id: string;
  plan_id: string;
  revision: number;
  change_summary: string;
  created_at: string;
}
