/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export interface PresentationDetail {
  id: string;
  project_id: string;
  plan_id: string;
  package_id?: string | null;
  title: string;
  description?: string;
  language: 'en' | 'ar' | 'mixed';
  direction: 'ltr' | 'rtl';
  theme_key: string;
  status: 'draft' | 'planned' | 'generated' | 'edited' | 'exported' | 'archived';
  scope: 'program' | 'day' | 'session' | 'topic';
  scope_id?: string | null;
  include_notes: boolean;
  target_slide_count?: number | null;
  slide_width_in: number;
  slide_height_in: number;
  settings: PresentationSettings;
  slide_count?: number;
  current_version?: number;
  archived_at?: string | null;
  created_at: string;
  updated_at: string;
  slides?: Slide[];
  theme?: Theme | null;
  exports?: ExportRecord[];
}
export interface PresentationSettings {
  content_depth?: 'concise' | 'standard' | 'detailed' | 'comprehensive';
  visual_style?: 'clean' | 'technical' | 'editorial' | 'bold';
  training_level?: 'beginner' | 'intermediate' | 'advanced' | 'expert';
  target_audience?: string;
  branding_text?: string;
  show_slide_numbers?: boolean;
  include_notes?: boolean;
  preferred_visuals?: boolean;
  slide_size?: '16:9' | '4:3';
}
export interface Slide {
  id: string;
  presentation_id: string;
  position: number;
  layout:
    | 'title'
    | 'course_overview'
    | 'agenda'
    | 'section_divider'
    | 'objectives'
    | 'topic_intro'
    | 'concept'
    | 'text_image'
    | 'image_focus'
    | 'two_column'
    | 'cards'
    | 'process_flow'
    | 'workflow'
    | 'timeline'
    | 'hierarchy'
    | 'procedure'
    | 'technical_diagram'
    | 'chart'
    | 'table'
    | 'case_study'
    | 'exercise'
    | 'group_activity'
    | 'quiz'
    | 'assessment'
    | 'takeaways'
    | 'summary'
    | 'references'
    | 'closing';
  title?: string;
  subtitle?: string;
  body?: SlideBody;
  notes?: string;
  language?: 'en' | 'ar' | 'mixed';
  direction?: 'ltr' | 'rtl';
  source_kind?: string;
  source_id?: string | null;
  elements?: SlideElement[];
  created_at: string;
  updated_at: string;
}
export interface SlideBody {
  /**
   * @maxItems 200
   */
  bullets?: string[];
  /**
   * @maxItems 3
   */
  columns?: [] | [ColumnSpec] | [ColumnSpec, ColumnSpec] | [ColumnSpec, ColumnSpec, ColumnSpec];
  /**
   * @maxItems 6
   */
  cards?:
    | []
    | [CardSpec]
    | [CardSpec, CardSpec]
    | [CardSpec, CardSpec, CardSpec]
    | [CardSpec, CardSpec, CardSpec, CardSpec]
    | [CardSpec, CardSpec, CardSpec, CardSpec, CardSpec]
    | [CardSpec, CardSpec, CardSpec, CardSpec, CardSpec, CardSpec];
  /**
   * @maxItems 20
   */
  steps?:
    | []
    | [string]
    | [string, string]
    | [string, string, string]
    | [string, string, string, string]
    | [string, string, string, string, string]
    | [string, string, string, string, string, string]
    | [string, string, string, string, string, string, string]
    | [string, string, string, string, string, string, string, string]
    | [string, string, string, string, string, string, string, string, string]
    | [string, string, string, string, string, string, string, string, string, string]
    | [string, string, string, string, string, string, string, string, string, string, string]
    | [string, string, string, string, string, string, string, string, string, string, string, string]
    | [string, string, string, string, string, string, string, string, string, string, string, string, string]
    | [string, string, string, string, string, string, string, string, string, string, string, string, string, string]
    | [
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string
      ]
    | [
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string
      ]
    | [
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string
      ]
    | [
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string
      ]
    | [
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string
      ]
    | [
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string,
        string
      ];
  table?: TableSpec | null;
  chart?: ChartSpec | null;
  diagram?: DiagramSpec | null;
  image?: ImageRef | null;
  quote?: string;
  answer?: string;
  note?: string;
}
export interface ColumnSpec {
  heading?: string;
  /**
   * @maxItems 200
   */
  items?: string[];
}
export interface CardSpec {
  title?: string;
  text?: string;
}
export interface TableSpec {
  /**
   * @minItems 1
   * @maxItems 12
   */
  columns:
    | [string]
    | [string, string]
    | [string, string, string]
    | [string, string, string, string]
    | [string, string, string, string, string]
    | [string, string, string, string, string, string]
    | [string, string, string, string, string, string, string]
    | [string, string, string, string, string, string, string, string]
    | [string, string, string, string, string, string, string, string, string]
    | [string, string, string, string, string, string, string, string, string, string]
    | [string, string, string, string, string, string, string, string, string, string, string]
    | [string, string, string, string, string, string, string, string, string, string, string, string];
  /**
   * @maxItems 200
   */
  rows?: string[][];
  column_align?: ('left' | 'center' | 'right')[];
  caption?: string;
}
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
export interface ImageRef {
  asset_id: string;
  caption?: string;
  alt?: string;
}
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
export interface ExportRecord {
  id: string;
  presentation_id: string;
  kind: 'pptx' | 'pdf';
  filename: string;
  byte_size?: number;
  status: 'completed' | 'failed';
  error?: string;
  slide_count?: number;
  created_at: string;
  completed_at?: string | null;
  url?: string;
}
