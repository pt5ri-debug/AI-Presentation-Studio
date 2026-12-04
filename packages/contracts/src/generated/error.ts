/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface ErrorResponse {
  error: ErrorBody;
}
export interface ErrorBody {
  code: string;
  message: string;
  details?: {
    [k: string]: unknown;
  };
  request_id?: string | null;
}
