/**
 * The model catalog: every model control.yaml can name, with its API id,
 * output cap, and price. Owned by the coding agent, not edited by hand in
 * control.yaml: prices and wire ids need checking against the provider.
 *
 * To offer a new model, add an entry here; control.yaml then refers to it by
 * its key. Each run records the entries it used in run.json.
 */
import type { ModelConfig } from './config.ts'

export const MODELS: Record<string, ModelConfig> = {
  'sonnet-5-5': {
    provider: 'anthropic',
    wireId: 'claude-sonnet-5-5',
    maxTokens: 16000,
    // effort left at the model default (high).
    price: { input: 2.0, output: 10.0, cacheRead: 0.1, cacheWrite: 2.5 },
  },
  'glm-5p3': {
    provider: 'fireworks',
    wireId: 'accounts/fireworks/models/glm-5p3',
    // 32k: GLM's raw reasoning sometimes ran past 16k before it acted.
    maxTokens: 32000,
    // fireworks.ai/models/fireworks/glm-5p3, checked 2026-11-25. Caching is automatic, no write charge.
    price: { input: 1.4, output: 4.4, cacheRead: 0.26, cacheWrite: 0 },
  },
}
