/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

/**
 * New order for a sibling list; every id must belong to the same parent.
 */
export interface ReorderPayload {
  /**
   * @minItems 1
   */
  ids: [string, ...string[]];
}
