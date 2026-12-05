/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface DiagramSpec {
  kind?: 'flow' | 'hierarchy' | 'timeline' | 'comparison' | 'relationship';
  /**
   * @maxItems 40
   */
  nodes?: DiagramNode[];
  /**
   * @maxItems 60
   */
  edges?: DiagramEdge[];
  direction?: 'ltr' | 'rtl';
}
export interface DiagramNode {
  id: string;
  label: string;
  group?: string;
}
export interface DiagramEdge {
  source: string;
  target: string;
  label?: string;
}
