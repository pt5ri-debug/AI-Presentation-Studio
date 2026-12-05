/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface ChartSeries {
  name: string;
  /**
   * @minItems 1
   * @maxItems 60
   */
  values: [number, ...number[]];
}
