// Adapted from crashlabsai/agent-mafia@33252e4 packages/seats/src/providers/openai-compat.ts (MIT, CrashLabs).
// Changes: Fireworks and OpenRouter; `input` is reported as UNCACHED tokens
// (prompt minus cached) to match the Anthropic adapter; reports finish_reason,
// and on OpenRouter the billed cost and the host that served the call.
import OpenAI from 'openai'
import {
  ProviderError,
  ZERO_USAGE,
  addUsage,
  resolveKey,
  type Provider,
  type Session,
  type SessionOptions,
  type TokenUsage,
  type Turn,
} from './provider.ts'
import { ACTION_IGNORED, ACTION_RECEIVED } from './anthropic.ts'

/**
 * Fireworks, over the OpenAI chat-completions wire format.
 *
 * Open-weight reasoning models there return their raw reasoning in
 * `message.reasoning_content` with no extra request flag, so fidelity is
 * `visible`. Fireworks caches prefixes automatically.
 */
export class FireworksProvider implements Provider {
  readonly id = 'fireworks'
  readonly envVars = ['FIREWORKS_API_KEY'] as const
  readonly envVar = 'FIREWORKS_API_KEY'
  readonly reasoningFidelity = 'visible' as const

  isConfigured(): boolean {
    return resolveKey(this.envVars) !== null
  }

  createSession(model: string, opts: SessionOptions): Session {
    const apiKey = resolveKey(this.envVars)
    if (!apiKey) throw new ProviderError(this.id, `set ${this.envVar}`)
    return new CompatSession({ id: this.id, apiKey, baseURL: 'https://api.fireworks.ai/inference/v1' }, model, opts)
  }
}

/**
 * OpenRouter: one key for many models, over the same wire format.
 *
 * Load-bearing settings:
 * - `provider.only`: OpenRouter serves open-weight models from dozens of hosts
 *   at different quantizations and picks one per request. Without a pin, one
 *   seat could change host mid-game. Each catalog entry names its host, and
 *   every call logs the host that actually served it.
 * - `sort` and `max_price`: one host can sell the same model at several prices
 *   (Fireworks has a half-price spot tier, a standard tier, and a dearer US
 *   one). The cheapest is tried first, then the next, never above list price.
 * - `require_parameters`: never route to a host that would silently ignore
 *   tools or the reasoning setting.
 * - `reasoning.effort` only when the catalog sets one. Otherwise each model
 *   runs at its own default, as in the pilot.
 * - Top-level `cache_control` for Claude models, as in the native adapter.
 *
 * Reasoning comes back in `message.reasoning` (raw for open-weight models, a
 * summary for Claude). The whole assistant message, including
 * `reasoning_details`, is sent back on later turns, which Claude requires.
 * Cost is taken from `usage.cost`, the amount OpenRouter actually billed.
 */
export class OpenRouterProvider implements Provider {
  readonly id = 'openrouter'
  readonly envVars = ['OPENROUTER_API_KEY'] as const
  readonly envVar = 'OPENROUTER_API_KEY'
  readonly reasoningFidelity = 'visible' as const

  isConfigured(): boolean {
    return resolveKey(this.envVars) !== null
  }

  createSession(model: string, opts: SessionOptions): Session {
    const apiKey = resolveKey(this.envVars)
    if (!apiKey) throw new ProviderError(this.id, `set ${this.envVar}`)
    const extraBody = {
      ...(opts.effort ? { reasoning: { effort: opts.effort } } : {}),
      ...(model.startsWith('anthropic/') ? { cache_control: { type: 'ephemeral' } } : {}),
      provider: {
        require_parameters: true,
        ...(opts.hosts ? { only: opts.hosts, sort: 'price' } : {}),
        // 1% of room, so rounding never shuts out the list price itself.
        ...(opts.maxPrice ? { max_price: { prompt: opts.maxPrice.input * 1.01, completion: opts.maxPrice.output * 1.01 } } : {}),
      },
    }
    return new CompatSession({ id: this.id, apiKey, baseURL: 'https://openrouter.ai/api/v1', extraBody }, model, opts)
  }
}

interface CompatEndpoint {
  id: string
  apiKey: string
  baseURL: string
  /** Extra top-level request fields this endpoint understands. */
  extraBody?: Record<string, unknown>
}

class CompatSession implements Session {
  private readonly client: OpenAI
  private readonly messages: OpenAI.Chat.ChatCompletionMessageParam[] = []
  private usage: TokenUsage = ZERO_USAGE
  /** tool_call ids from the last turn, still owed a result. */
  private owed: string[] = []
  private readonly endpoint: CompatEndpoint
  private readonly model: string
  private readonly opts: SessionOptions

  constructor(endpoint: CompatEndpoint, model: string, opts: SessionOptions) {
    this.endpoint = endpoint
    this.model = model
    this.opts = opts
    // No retries inside the SDK: they would be unlogged and their cost uncounted. ask() retries.
    this.client = new OpenAI({ apiKey: endpoint.apiKey, baseURL: endpoint.baseURL, maxRetries: 0 })
    this.messages.push({ role: 'system', content: opts.system })
  }

  async send(userContent: string, signal?: AbortSignal): Promise<Turn> {
    const turn: OpenAI.Chat.ChatCompletionMessageParam[] = [
      ...this.owed.map((id, i) => ({
        role: 'tool' as const,
        tool_call_id: id,
        content: i === 0 ? ACTION_RECEIVED : ACTION_IGNORED,
      })),
      { role: 'user' as const, content: userContent },
    ]

    const response = await this.client.chat.completions.create(
      {
        model: this.model,
        max_completion_tokens: this.opts.maxTokens ?? 16000,
        messages: [...this.messages, ...turn],
        tools: this.opts.tools.map((t) => ({
          type: 'function' as const,
          function: { name: t.name, description: t.description, parameters: t.parameters },
        })),
        ...this.endpoint.extraBody,
      },
      { signal },
    )

    // OpenRouter can answer 200 with an error in place of the choices, or end a
    // reply with finish_reason "error" when the host fails partway. Neither is
    // the model's turn, so neither goes into the history.
    const choice = response.choices?.[0]
    if (!choice) throw new ProviderError(this.endpoint.id, `response had no choices: ${JSON.stringify(response).slice(0, 300)}`, true)
    if ((choice.finish_reason as string) === 'error') throw new ProviderError(this.endpoint.id, 'the host failed partway through its reply', true)
    const message = choice.message
    // Committed only on success, so a failed call can be retried cleanly.
    this.messages.push(...turn, message)
    this.owed = (message.tool_calls ?? []).map((c) => c.id)

    const extra = message as unknown as Record<string, unknown>
    const raw = extra['reasoning_content'] ?? extra['reasoning']
    const reasoning = typeof raw === 'string' && raw.length > 0 ? raw : null

    let toolCall: Turn['toolCall'] = null
    const first = message.tool_calls?.[0]
    if (first && first.type === 'function') {
      // Malformed arguments are the model's failure, not the provider's: keep
      // the exchange and surface it as "no tool call" so the seat retries.
      let args: unknown
      try {
        args = JSON.parse(first.function.arguments)
      } catch {
        args = null
        // This message is resent on every later turn, and a host may refuse broken JSON.
        first.function.arguments = '{}'
      }
      toolCall =
        args !== null && typeof args === 'object' && !Array.isArray(args)
          ? { name: first.function.name, arguments: args as Record<string, unknown> }
          : null
    }

    const prompt = response.usage?.prompt_tokens ?? 0
    const cached = response.usage?.prompt_tokens_details?.cached_tokens ?? 0
    // OpenRouter-only fields: cache writes, the billed cost, and the serving host.
    const usageExtra = (response.usage ?? {}) as unknown as { cost?: unknown; prompt_tokens_details?: { cache_write_tokens?: unknown } }
    const written = Number(usageExtra.prompt_tokens_details?.cache_write_tokens ?? 0) || 0
    const servedBy = (response as unknown as { provider?: unknown }).provider
    const turnUsage: TokenUsage = {
      input: prompt - cached - written,
      output: response.usage?.completion_tokens ?? 0,
      cacheRead: cached,
      cacheWrite: written,
    }
    this.usage = addUsage(this.usage, turnUsage)

    return {
      responseId: response.id ?? null,
      reasoning,
      reasoningAvailable: reasoning !== null,
      text: message.content && message.content.length > 0 ? message.content : null,
      toolCall,
      usage: turnUsage,
      stopReason: choice.finish_reason ?? null,
      ...(typeof usageExtra.cost === 'number' ? { costUsd: usageExtra.cost } : {}),
      ...(typeof servedBy === 'string' ? { servedBy } : {}),
      ...(typeof response.model === 'string' ? { servedModel: response.model } : {}),
    }
  }

  totals(): TokenUsage {
    return this.usage
  }
}
