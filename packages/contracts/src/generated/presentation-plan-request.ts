/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface PlanRequest {
  scope?: ('program' | 'day' | 'session' | 'topic') | null;
  scope_id?: string | null;
  target_slide_count?: number | null;
  include_notes?: boolean | null;
  language?: ('en' | 'ar' | 'mixed') | null;
  theme_key?: string | null;
}
