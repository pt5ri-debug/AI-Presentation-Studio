/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface TrainingSessionCreate {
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
  position?: number | null;
}
