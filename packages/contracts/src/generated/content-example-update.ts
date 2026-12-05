/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface ContentExampleUpdate {
  title?: string | null;
  description?: string | null;
  classification?: ('hypothetical' | 'user_provided' | 'source_supported') | null;
  difficulty?: ('beginner' | 'intermediate' | 'advanced' | 'expert') | null;
  objective_id?: string | null;
  scenario?: string | null;
  required_information?: string | null;
  tasks?: string[] | null;
  expected_answer?: string | null;
  explanation?: string | null;
  reference_ids?: string[] | null;
  position?: number | null;
}
