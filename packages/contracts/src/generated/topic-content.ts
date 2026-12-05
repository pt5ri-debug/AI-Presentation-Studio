/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface TopicContent {
  title: string;
  introduction?: string;
  prerequisites?: string;
  /**
   * @maxItems 200
   */
  key_concepts?: string[];
  detailed_explanation?: string;
  /**
   * @maxItems 200
   */
  procedures?: string[];
  /**
   * @maxItems 200
   */
  common_mistakes?: string[];
  /**
   * @maxItems 200
   */
  best_practices?: string[];
  /**
   * @maxItems 200
   */
  discussion_questions?: string[];
  /**
   * @maxItems 200
   */
  key_takeaways?: string[];
  summary?: string;
  depth?: 'concise' | 'standard' | 'detailed' | 'comprehensive';
  id: string;
  package_id: string;
  topic_id: string;
  status: 'draft' | 'generated' | 'edited' | 'approved';
  origin: 'ai' | 'manual';
  manually_edited: boolean;
  version: number;
  ai_task_id?: string | null;
  sections?: ContentSection[];
  created_at: string;
  updated_at: string;
}
export interface ContentSection {
  id: string;
  topic_content_id: string;
  section_type: string;
  heading: string;
  body: string;
  position: number;
  origin: 'ai' | 'manual';
  manually_edited: boolean;
  created_at: string;
  updated_at: string;
}
