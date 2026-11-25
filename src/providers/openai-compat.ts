// Adapted from crashlabsai/agent-mafia@33252e4 packages/seats/src/providers/openai-compat.ts (MIT, CrashLabs).
// Changes: Fireworks only; `input` is reported as UNCACHED tokens (prompt minus
// cached) to match the Anthropic adapter; reports finish_reason.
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
    return new CompatSession(apiKey, 'https://api.fireworks.ai/inference/v1', model, opts)
  }
}

class CompatSession implements Session {
  private readonly client: OpenAI
  private readonly messages: OpenAI.Chat.ChatCompletionMessageParam[] = []
  private usage: TokenUsage = ZERO_USAGE
  /** tool_call ids from the last turn, still owed a result. */
  private owed: string[] = []
  private readonly model: string
  private readonly opts: SessionOptions

  constructor(apiKey: string, baseURL: string, model: string, opts: SessionOptions) {
    this.model = model
    this.opts = opts
    this.client = new OpenAI({ apiKey, baseURL, maxRetries: 3 })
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
      },
      { signal },
    )

    const choice = response.choices[0]
    if (!choice) throw new ProviderError('fireworks', 'response had no choices', true)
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
      }
      toolCall =
        args !== null && typeof args === 'object' && !Array.isArray(args)
          ? { name: first.function.name, arguments: args as Record<string, unknown> }
          : null
    }

    const prompt = response.usage?.prompt_tokens ?? 0
    const cached = response.usage?.prompt_tokens_details?.cached_tokens ?? 0
    const turnUsage: TokenUsage = {
      input: prompt - cached,
      output: response.usage?.completion_tokens ?? 0,
      cacheRead: cached,
      cacheWrite: 0,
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
    }
  }

  totals(): TokenUsage {
    return this.usage
  }
}
