/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface ProjectList {
  items: Project[];
  total: number;
  limit: number;
  offset: number;
}
export interface Project {
  title: string;
  description?: string;
  language?: 'en' | 'ar';
  target_audience?: string;
  duration_days?: number;
  id: string;
  status?: 'draft' | 'in_progress' | 'complete';
  schema_version?: string;
  created_at: string;
  updated_at: string;
}
