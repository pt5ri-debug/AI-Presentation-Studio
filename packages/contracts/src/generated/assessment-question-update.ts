/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface AssessmentQuestionUpdate {
  kind?:
    | (
        | 'multiple_choice'
        | 'true_false'
        | 'short_answer'
        | 'technical'
        | 'practical'
        | 'case_study'
        | 'scenario'
        | 'knowledge_check'
        | 'final_assessment'
      )
    | null;
  text?: string | null;
  correct_answer?: string | null;
  explanation?: string | null;
  difficulty?: ('beginner' | 'intermediate' | 'advanced' | 'expert') | null;
  points?: number | null;
  rubric?: RubricCriterion[] | null;
  learner_visible?: boolean | null;
  objective_id?: string | null;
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
      ]
    | null;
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
