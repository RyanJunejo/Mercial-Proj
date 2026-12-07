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

  // Through OpenRouter (one key for every model). Each entry pins one host, so
  // a run never moves between hosts or quantizations. Cost is what OpenRouter
  // bills per call; the prices here are the pinned host's list prices, from
  // openrouter.ai/api/v1/models/<id>/endpoints, checked 2026-11-30.
  // Sonnet, Opus and DeepSeek have their effort set. GLM runs at its default
  // (noted per entry).
  'or-sonnet-5-5': {
    provider: 'openrouter',
    wireId: 'anthropic/claude-sonnet-5.5',
    hosts: ['anthropic'],
    fidelity: 'summary',
    maxTokens: 16000,
    // Also the default. Sent since 2026-12-07, when it became the reviewer.
    effort: 'high',
    price: { input: 2.0, output: 10.0, cacheRead: 0.1, cacheWrite: 2.5 },
  },
  'or-opus-5-5': {
    provider: 'openrouter',
    wireId: 'anthropic/claude-opus-5.5',
    hosts: ['anthropic'],
    fidelity: 'summary',
    maxTokens: 16000,
    // Set since 2026-12-07. Before that none was sent: OpenRouter lists high as
    // the default, Anthropic's own default is medium, and the logs can't tell.
    effort: 'high',
    price: { input: 4.0, output: 20.0, cacheRead: 0.2, cacheWrite: 5.0 },
  },
  'or-glm-5-3': {
    provider: 'openrouter',
    wireId: 'z-ai/glm-5.3',
    // Same host as the pilot's direct `glm-5p3` runs.
    hosts: ['fireworks'],
    maxTokens: 32000,
    // Default effort: max. It also accepts high and low, the lever for its cost.
    price: { input: 1.4, output: 4.4, cacheRead: 0.26, cacheWrite: 0 },
  },
  'or-deepseek-flash': {
    provider: 'openrouter',
    wireId: 'deepseek/deepseek-v4.1-flash',
    hosts: ['fireworks'],
    maxTokens: 32000,
    // Raw reasoning, at about a quarter of GLM's price. High is also the default,
    // but earlier games (before 2026-12-07) did not send it.
    effort: 'high',
    price: { input: 0.3, output: 1.2, cacheRead: 0.006, cacheWrite: 0 },
  },
}
