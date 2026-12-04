/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface TrainingPlanDetail {
  title: string;
  main_subject?: string;
  description?: string;
  target_audience?: string;
  training_level?: 'beginner' | 'intermediate' | 'advanced' | 'expert';
  training_language?: 'en' | 'ar' | 'mixed';
  total_training_days?: number;
  daily_training_hours?: number;
  prerequisites?: string;
  expected_outcomes?: string;
  id: string;
  project_id: string;
  planned_total_minutes?: number;
  status?: 'draft' | 'under_review' | 'approved';
  revision?: number;
  archived_at?: string | null;
  created_at: string;
  updated_at: string;
  days?: TrainingDay[];
  allocation: PlanAllocation;
  validation: ValidationReport;
}
export interface TrainingDay {
  day_number: number;
  scheduled_date?: string | null;
  start_time?: string;
  end_time?: string;
  objectives?: string;
  summary?: string;
  id: string;
  plan_id: string;
  position: number;
  working_minutes?: number;
  instructional_minutes?: number;
  break_minutes?: number;
  unallocated_minutes?: number;
  utilization_percent?: number;
  sessions?: TrainingSession[];
  created_at: string;
  updated_at: string;
}
export interface TrainingSession {
  title: string;
  description?: string;
  start_time: string;
  end_time: string;
  session_type?:
    | 'lecture'
    | 'practical_demonstration'
    | 'workshop'
    | 'case_study'
    | 'group_discussion'
    | 'assessment'
    | 'review'
    | 'break';
  trainer_notes?: string;
  id: string;
  day_id: string;
  position: number;
  duration_minutes?: number;
  topics?: Topic[];
  activities?: SessionActivity[];
  created_at: string;
  updated_at: string;
}
export interface Topic {
  title: string;
  description?: string;
  parent_id?: string | null;
  estimated_minutes?: number;
  is_flexible?: boolean;
  difficulty?: 'beginner' | 'intermediate' | 'advanced' | 'expert';
  priority?: 'low' | 'normal' | 'high' | 'critical';
  prerequisites?: string;
  trainer_notes?: string;
  completion_status?: 'not_started' | 'in_progress' | 'complete';
  id: string;
  session_id: string;
  position: number;
  objectives?: LearningObjective[];
  children?: Topic[];
  created_at: string;
  updated_at: string;
}
export interface LearningObjective {
  description: string;
  measurable_outcome?: string;
  bloom_level?: 'remember' | 'understand' | 'apply' | 'analyze' | 'evaluate' | 'create';
  assessment_method?: string;
  priority?: 'low' | 'normal' | 'high' | 'critical';
  id: string;
  topic_id: string;
  position: number;
  created_at: string;
  updated_at: string;
}
export interface SessionActivity {
  title: string;
  kind?: 'lecture' | 'practical' | 'discussion' | 'assessment' | 'break';
  duration_minutes?: number;
  description?: string;
  id: string;
  session_id: string;
  position: number;
  created_at: string;
  updated_at: string;
}
export interface PlanAllocation {
  total_working_minutes: number;
  instructional_minutes: number;
  break_minutes: number;
  unallocated_minutes: number;
  planned_total_minutes: number;
  utilization_percent: number;
  overbooked: boolean;
  days?: DayAllocation[];
}
export interface DayAllocation {
  day_id: string;
  day_number: number;
  start_time: string;
  end_time: string;
  working_minutes: number;
  instructional_minutes: number;
  break_minutes: number;
  unallocated_minutes: number;
  overbooked_minutes: number;
  utilization_percent: number;
  conflicts?: string[];
}
export interface ValidationReport {
  level: 'valid' | 'warning' | 'error';
  issues?: ValidationIssue[];
  error_count?: number;
  warning_count?: number;
}
export interface ValidationIssue {
  level: 'valid' | 'warning' | 'error';
  code: string;
  message: string;
  path?: string;
  target_type?: string;
  target_id?: string | null;
}
