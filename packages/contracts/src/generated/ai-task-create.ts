/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

export type TaskKind =
  | 'outline'
  | 'content'
  | 'research'
  | 'objectives'
  | 'trainer_notes'
  | 'exercises'
  | 'quiz'
  | 'diagram'
  | 'qa_review'
  | 'translation';

export interface AITaskCreate {
  task: TaskKind;
  prompt?: string | null;
  template_key?: string | null;
  template_variables?: {
    [k: string]: string;
  };
  project_id?: string | null;
  locale?: 'en' | 'ar';
  mode?: ('local_only' | 'cloud_only' | 'hybrid' | 'manual') | null;
  provider_id?: string | null;
  model?: string | null;
  temperature?: number;
  max_tokens?: number;
  json_schema?: {
    [k: string]: unknown;
  } | null;
  timeout_seconds?: number | null;
  idempotency_key?: string | null;
  /**
   * @maxItems 4
   */
  required_capabilities?:
    | []
    | ['chat' | 'json' | 'streaming' | 'vision' | 'tools']
    | ['chat' | 'json' | 'streaming' | 'vision' | 'tools', 'chat' | 'json' | 'streaming' | 'vision' | 'tools']
    | [
        'chat' | 'json' | 'streaming' | 'vision' | 'tools',
        'chat' | 'json' | 'streaming' | 'vision' | 'tools',
        'chat' | 'json' | 'streaming' | 'vision' | 'tools'
      ]
    | [
        'chat' | 'json' | 'streaming' | 'vision' | 'tools',
        'chat' | 'json' | 'streaming' | 'vision' | 'tools',
        'chat' | 'json' | 'streaming' | 'vision' | 'tools',
        'chat' | 'json' | 'streaming' | 'vision' | 'tools'
      ];
}
