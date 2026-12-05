/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface AssessmentQuestionList {
  items: AssessmentQuestion[];
  total: number;
  learner_safe?: boolean;
}
export interface AssessmentQuestion {
  kind?:
    | 'multiple_choice'
    | 'true_false'
    | 'short_answer'
    | 'technical'
    | 'practical'
    | 'case_study'
    | 'scenario'
    | 'knowledge_check'
    | 'final_assessment';
  text: string;
  correct_answer?: string;
  explanation?: string;
  difficulty?: 'beginner' | 'intermediate' | 'advanced' | 'expert';
  points?: number;
  /**
   * @maxItems 50
   */
  rubric?: RubricCriterion[];
  learner_visible?: boolean;
  id: string;
  package_id: string;
  session_id?: string | null;
  topic_id?: string | null;
  objective_id?: string | null;
  position: number;
  options?: AssessmentOption[];
  created_at: string;
  updated_at: string;
}
export interface RubricCriterion {
  criterion: string;
  description?: string;
  points?: number;
}
export interface AssessmentOption {
  id: string;
  question_id: string;
  text: string;
  is_correct: boolean;
  position: number;
}
