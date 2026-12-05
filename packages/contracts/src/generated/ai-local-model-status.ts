/* eslint-disable */
/**
 * Generated from backend JSON Schema by `npm run contracts:generate`.
 * Do not edit by hand.
 */

/**
 * State of the in-process llama.cpp engine and its GGUF catalogue.
 */
export interface LocalModelStatus {
  engine?: 'llama_cpp';
  engine_available: boolean;
  models_dir?: string | null;
  model_count?: number;
  models?: string[];
  selected_model?: string | null;
  loaded_models?: string[];
  context_window: number;
  gpu_layers: number;
  threads: number;
  message?: string | null;
}
