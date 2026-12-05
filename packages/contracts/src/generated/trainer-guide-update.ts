/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface TrainerGuideUpdate {
  preparation?: string | null;
  materials?: string[] | null;
  opening?: string | null;
  sequence?: SequenceItem[] | null;
  key_points?: string[] | null;
  suggested_explanations?: string[] | null;
  questions?: string[] | null;
  expected_responses?: string[] | null;
  misconceptions?: string[] | null;
  demonstration?: string | null;
  facilitation?: string | null;
  time_management?: string | null;
  transitions?: string[] | null;
  knowledge_checks?: string[] | null;
  closing?: string | null;
}
export interface SequenceItem {
  minutes?: number;
  activity: string;
  notes?: string;
}
