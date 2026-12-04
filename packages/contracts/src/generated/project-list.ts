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
  query?: string | null;
}
export interface Project {
  name: string;
  description?: string;
  main_subject?: string;
  presentation_language?: 'en' | 'ar' | 'mixed';
  interface_language?: 'en' | 'ar';
  target_audience?: string;
  training_level?: 'beginner' | 'intermediate' | 'advanced' | 'expert';
  training_days?: number;
  location?: string;
  id: string;
  status?: 'draft' | 'in_progress' | 'complete';
  schema_version?: string;
  created_at: string;
  updated_at: string;
  last_opened_at?: string | null;
}
