/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface PresentationEditEventList {
  items?: PresentationEditEvent[];
  total?: number;
}
export interface PresentationEditEvent {
  id: string;
  presentation_id: string;
  slide_id?: string | null;
  action: string;
  actor?: string;
  summary?: string;
  undone?: boolean;
  redoable?: boolean;
  created_at: string;
}
