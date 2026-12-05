/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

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
