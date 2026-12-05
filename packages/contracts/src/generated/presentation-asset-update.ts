/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface AssetUpdate {
  source?: ('user_upload' | 'verified_external' | 'ai_generated' | 'unverified') | null;
  attribution?: string | null;
  license?: string | null;
  verification?: ('verified' | 'user_provided' | 'ai_generated' | 'unverified') | null;
  topic_id?: string | null;
}
