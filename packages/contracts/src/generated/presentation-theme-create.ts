/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface ThemeCreate {
  name: string;
  description?: string;
  tokens?: ThemeTokens;
  key?: string | null;
  project_id?: string | null;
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
