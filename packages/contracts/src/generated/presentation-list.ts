/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface PresentationList {
  items: PresentationSummary[];
  total: number;
}
export interface PresentationSummary {
  id: string;
  project_id: string;
  plan_id: string;
  package_id?: string | null;
  title: string;
  language: 'en' | 'ar' | 'mixed';
  direction: 'ltr' | 'rtl';
  theme_key: string;
  status: 'draft' | 'planned' | 'generated' | 'edited' | 'exported' | 'archived';
  scope: 'program' | 'day' | 'session' | 'topic';
  slide_count?: number;
  target_slide_count?: number | null;
  current_version?: number;
  updated_at: string;
}
