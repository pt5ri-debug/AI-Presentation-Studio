/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface TrainingSessionUpdate {
  title?: string | null;
  description?: string | null;
  start_time?: string | null;
  end_time?: string | null;
  session_type?:
    | (
        | 'lecture'
        | 'practical_demonstration'
        | 'workshop'
        | 'case_study'
        | 'group_discussion'
        | 'assessment'
        | 'review'
        | 'break'
      )
    | null;
  trainer_notes?: string | null;
}
