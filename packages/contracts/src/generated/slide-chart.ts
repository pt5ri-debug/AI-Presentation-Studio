/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface ChartSpec {
  kind?: 'bar' | 'column' | 'line' | 'pie' | 'doughnut' | 'area' | 'scatter';
  title?: string;
  /**
   * @maxItems 60
   */
  categories?: string[];
  /**
   * @maxItems 6
   */
  series?:
    | []
    | [ChartSeries]
    | [ChartSeries, ChartSeries]
    | [ChartSeries, ChartSeries, ChartSeries]
    | [ChartSeries, ChartSeries, ChartSeries, ChartSeries]
    | [ChartSeries, ChartSeries, ChartSeries, ChartSeries, ChartSeries]
    | [ChartSeries, ChartSeries, ChartSeries, ChartSeries, ChartSeries, ChartSeries];
  unit?: string;
  show_legend?: boolean;
  show_labels?: boolean;
}
export interface ChartSeries {
  name: string;
  /**
   * @minItems 1
   * @maxItems 60
   */
  values: [number, ...number[]];
}
