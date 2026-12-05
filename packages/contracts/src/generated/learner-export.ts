/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

/**
 * What Phase 5 receives: learner-visible content only.
 */
export interface LearnerExport {
  package_id: string;
  session_id: string;
  material: LearnerMaterial;
  questions?: AssessmentQuestion[];
  excluded_question_count?: number;
}
export interface LearnerMaterial {
  notes?: string;
  /**
   * @maxItems 200
   */
  summaries?: string[];
  /**
   * @maxItems 200
   */
  definitions?: string[];
  /**
   * @maxItems 200
   */
  examples?: string[];
  /**
   * @maxItems 200
   */
  exercises?: string[];
  /**
   * @maxItems 200
   */
  reference_list?: string[];
  /**
   * @maxItems 200
   */
  practice_questions?: string[];
  note_areas?: string;
  visibility?: 'trainer' | 'learner' | 'both';
  include_answers?: boolean;
  id: string;
  package_id: string;
  session_id: string;
  status: 'draft' | 'generated' | 'edited' | 'approved';
  origin: 'ai' | 'manual';
  manually_edited: boolean;
  created_at: string;
  updated_at: string;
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
