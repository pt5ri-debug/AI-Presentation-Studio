/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface ContentActivity {
  kind?:
    | 'individual_exercise'
    | 'group_activity'
    | 'workshop'
    | 'practical_demonstration'
    | 'role_play'
    | 'case_study_discussion'
    | 'problem_solving'
    | 'review';
  title: string;
  purpose?: string;
  instructions?: string;
  /**
   * @maxItems 200
   */
  materials?: string[];
  duration_minutes?: number;
  format?: 'individual' | 'group';
  group_size?: string;
  expected_output?: string;
  evaluation_criteria?: string;
  /**
   * @maxItems 200
   */
  objective_ids?: string[];
  trainer_instructions?: string;
  id: string;
  package_id: string;
  session_id: string;
  topic_id?: string | null;
  position: number;
  created_at: string;
  updated_at: string;
}
