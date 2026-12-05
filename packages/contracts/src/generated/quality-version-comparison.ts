/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface QualityVersionComparison {
  presentation_id: string;
  from_version: number;
  to_version: number;
  added?: QualitySlideChange[];
  removed?: QualitySlideChange[];
  changed?: QualitySlideChange[];
}
export interface QualitySlideChange {
  slide_id: string;
  title: string;
  fields?: string[];
}
