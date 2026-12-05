/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface Presentation {
  id: string;
  project_id: string;
  plan_id: string;
  package_id?: string | null;
  title: string;
  description?: string;
  language: 'en' | 'ar' | 'mixed';
  direction: 'ltr' | 'rtl';
  theme_key: string;
  status: 'draft' | 'planned' | 'generated' | 'edited' | 'exported' | 'archived';
  scope: 'program' | 'day' | 'session' | 'topic';
  scope_id?: string | null;
  include_notes: boolean;
  target_slide_count?: number | null;
  slide_width_in: number;
  slide_height_in: number;
  settings: PresentationSettings;
  slide_count?: number;
  current_version?: number;
  archived_at?: string | null;
  created_at: string;
  updated_at: string;
}
export interface PresentationSettings {
  content_depth?: 'concise' | 'standard' | 'detailed' | 'comprehensive';
  visual_style?: 'clean' | 'technical' | 'editorial' | 'bold';
  training_level?: 'beginner' | 'intermediate' | 'advanced' | 'expert';
  target_audience?: string;
  branding_text?: string;
  show_slide_numbers?: boolean;
  include_notes?: boolean;
  preferred_visuals?: boolean;
  slide_size?: '16:9' | '4:3';
}
