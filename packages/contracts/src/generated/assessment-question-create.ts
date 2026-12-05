/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface AssessmentQuestionCreate {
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
  session_id?: string | null;
  topic_id?: string | null;
  objective_id?: string | null;
  /**
   * @maxItems 12
   */
  options?:
    | []
    | [AssessmentOptionInput]
    | [AssessmentOptionInput, AssessmentOptionInput]
    | [AssessmentOptionInput, AssessmentOptionInput, AssessmentOptionInput]
    | [AssessmentOptionInput, AssessmentOptionInput, AssessmentOptionInput, AssessmentOptionInput]
    | [
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput
      ]
    | [
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput
      ]
    | [
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput
      ]
    | [
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput
      ]
    | [
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput
      ]
    | [
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput
      ]
    | [
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput
      ]
    | [
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput,
        AssessmentOptionInput
      ];
  position?: number | null;
}
export interface RubricCriterion {
  criterion: string;
  description?: string;
  points?: number;
}
export interface AssessmentOptionInput {
  text: string;
  is_correct?: boolean;
  position?: number | null;
}
