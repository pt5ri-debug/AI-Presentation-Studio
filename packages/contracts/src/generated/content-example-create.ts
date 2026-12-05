/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface ContentExampleCreate {
  title: string;
  description?: string;
  classification?: 'hypothetical' | 'user_provided' | 'source_supported';
  difficulty?: 'beginner' | 'intermediate' | 'advanced' | 'expert';
  objective_id?: string | null;
  scenario?: string;
  required_information?: string;
  /**
   * @maxItems 200
   */
  tasks?: string[];
  expected_answer?: string;
  explanation?: string;
  /**
   * @maxItems 200
   */
  reference_ids?: string[];
  topic_id: string;
  position?: number | null;
}
