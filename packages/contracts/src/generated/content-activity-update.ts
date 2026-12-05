/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface ContentActivityUpdate {
  kind?:
    | (
        | 'individual_exercise'
        | 'group_activity'
        | 'workshop'
        | 'practical_demonstration'
        | 'role_play'
        | 'case_study_discussion'
        | 'problem_solving'
        | 'review'
      )
    | null;
  title?: string | null;
  purpose?: string | null;
  instructions?: string | null;
  materials?: string[] | null;
  duration_minutes?: number | null;
  format?: ('individual' | 'group') | null;
  group_size?: string | null;
  expected_output?: string | null;
  evaluation_criteria?: string | null;
  objective_ids?: string[] | null;
  trainer_instructions?: string | null;
  position?: number | null;
}
