/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface QualityReviewRequest {
  scope?: 'full' | 'slide' | 'element';
  /**
   * @maxItems 200
   */
  slide_ids?: string[];
  /**
   * @maxItems 200
   */
  element_ids?: string[];
  /**
   * @maxItems 8
   */
  categories?:
    | []
    | ['content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity']
    | [
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity',
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity'
      ]
    | [
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity',
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity',
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity'
      ]
    | [
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity',
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity',
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity',
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity'
      ]
    | [
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity',
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity',
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity',
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity',
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity'
      ]
    | [
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity',
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity',
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity',
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity',
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity',
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity'
      ]
    | [
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity',
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity',
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity',
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity',
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity',
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity',
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity'
      ]
    | [
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity',
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity',
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity',
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity',
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity',
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity',
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity',
        'content' | 'language' | 'visual' | 'data' | 'notes' | 'references' | 'direction' | 'integrity'
      ];
  include_ai?: boolean;
  actor?: string;
}
