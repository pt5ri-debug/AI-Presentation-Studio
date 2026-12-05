/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface ContentPackageDetail {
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
  days?: ContentDaySummary[];
  counts?: ContentCounts;
}
export interface ContentDaySummary {
  id: string;
  day_number: number;
  start_time: string;
  end_time: string;
  sessions?: ContentSessionSummary[];
}
export interface ContentSessionSummary {
  id: string;
  day_id: string;
  day_number: number;
  title: string;
  session_type: string;
  duration_minutes?: number;
  topics?: TopicContentSummary[];
  has_trainer_guide?: boolean;
  has_learner_material?: boolean;
  activity_count?: number;
  activity_minutes?: number;
  question_count?: number;
  overallocated_minutes?: number;
}
export interface TopicContentSummary {
  topic_id: string;
  title: string;
  depth: 'concise' | 'standard' | 'detailed' | 'comprehensive';
  has_content: boolean;
  manually_edited: boolean;
  objective_count?: number;
  example_count?: number;
}
export interface ContentCounts {
  topics_total?: number;
  topics_with_content?: number;
  examples?: number;
  activities?: number;
  questions?: number;
  references?: number;
  trainer_guides?: number;
  learner_materials?: number;
  errors?: number;
  warnings?: number;
}
