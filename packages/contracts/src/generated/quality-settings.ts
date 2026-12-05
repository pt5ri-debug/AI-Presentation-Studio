/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface QualitySettings {
  id: string;
  project_id?: string | null;
  rules?: QualityRules;
  created_at?: string | null;
  updated_at?: string | null;
}
export interface QualityRules {
  max_bullets?: number;
  max_chars_per_bullet?: number;
  max_text_chars_per_slide?: number;
  max_elements_per_slide?: number;
  min_font_pt?: number;
  min_contrast_ratio?: number;
  overlap_tolerance_in?: number;
  require_notes?: boolean;
  require_objectives_slide?: boolean;
  require_summary_slide?: boolean;
  require_references?: boolean;
  require_exercises?: boolean;
  require_case_studies?: boolean;
  require_pptx?: boolean;
  require_pdf?: boolean;
  major_blocks_approval?: boolean;
  minor_blocks_approval?: boolean;
  allow_major_exceptions?: boolean;
  ai_review_enabled?: boolean;
}
