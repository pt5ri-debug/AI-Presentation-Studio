/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface SlideElement {
  id: string;
  kind: 'text' | 'image' | 'shape' | 'table' | 'chart' | 'diagram' | 'footer';
  x: number;
  y: number;
  w: number;
  h: number;
  z_index?: number;
  payload?: {
    [k: string]: unknown;
  };
}
