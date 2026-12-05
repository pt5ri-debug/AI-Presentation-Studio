/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface PresentationCreate {
  project_id: string;
  plan_id: string;
  package_id?: string | null;
  title?: string | null;
  description?: string | null;
  language?: ('en' | 'ar' | 'mixed') | null;
  direction?: ('ltr' | 'rtl') | null;
  theme_key?: string | null;
  scope?: 'program' | 'day' | 'session' | 'topic';
  scope_id?: string | null;
  include_notes?: boolean | null;
  target_slide_count?: number | null;
  settings?: PresentationSettings | null;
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
