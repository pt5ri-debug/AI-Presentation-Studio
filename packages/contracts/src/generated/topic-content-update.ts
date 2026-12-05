/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface TopicContentUpdate {
  title?: string | null;
  introduction?: string | null;
  prerequisites?: string | null;
  key_concepts?: string[] | null;
  detailed_explanation?: string | null;
  procedures?: string[] | null;
  common_mistakes?: string[] | null;
  best_practices?: string[] | null;
  discussion_questions?: string[] | null;
  key_takeaways?: string[] | null;
  summary?: string | null;
  depth?: ('concise' | 'standard' | 'detailed' | 'comprehensive') | null;
}
