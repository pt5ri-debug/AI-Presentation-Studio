/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface ContentPackageList {
  items: ContentPackage[];
  total: number;
}
export interface ContentPackage {
  title: string;
  description?: string;
  language?: 'en' | 'ar' | 'mixed';
  training_level?: 'beginner' | 'intermediate' | 'advanced' | 'expert';
  target_audience?: string;
  content_depth?: 'concise' | 'standard' | 'detailed' | 'comprehensive';
  id: string;
  project_id: string;
  plan_id: string;
  status: 'draft' | 'generating' | 'generated' | 'under_review' | 'revision_required' | 'approved' | 'archived';
  approval_status: 'pending' | 'approved' | 'rejected' | 'revision_required';
  current_version: number;
  last_generated_at?: string | null;
  archived_at?: string | null;
  created_at: string;
  updated_at: string;
}
