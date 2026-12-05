/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface ThemeList {
  items: Theme[];
  total: number;
}
export interface Theme {
  name: string;
  description?: string;
  tokens?: ThemeTokens;
  id: string;
  key: string;
  project_id?: string | null;
  builtin?: boolean;
  created_at?: string | null;
  updated_at?: string | null;
}
export interface ThemeTokens {
  primary?: string;
  secondary?: string;
  accent?: string;
  background?: string;
  surface?: string;
  text?: string;
  muted?: string;
  heading_font?: string;
  body_font?: string;
  arabic_heading_font?: string;
  arabic_body_font?: string;
  title_size?: number;
  heading_size?: number;
  body_size?: number;
  caption_size?: number;
  show_slide_numbers?: boolean;
  footer_text?: string;
  chart_colors?: string[];
}
