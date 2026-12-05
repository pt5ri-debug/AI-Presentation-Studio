/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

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
