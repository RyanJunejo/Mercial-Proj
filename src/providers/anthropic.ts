// Adapted from crashlabsai/agent-mafia@33252e4 packages/seats/src/providers/anthropic.ts (MIT, CrashLabs).
// Changes: keeps every thinking block (not just the last), sends effort, uses
// top-level automatic caching, reports stop_reason, drops model-catalog lookup
// (we only run current adaptive-thinking models).
import Anthropic from '@anthropic-ai/sdk'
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

/**
 * Native Anthropic adapter.
 *
 * Load-bearing settings:
 * - `display: 'summarized'`: the default (`omitted`) returns empty thinking
 *   text, which would leave every Claude seat with no reasoning trace at all.
 *   Claude never returns raw chain of thought, so fidelity is `summary`.
 * - Top-level `cache_control`: each wake resends the whole game, so without a
 *   rolling cache hit cost grows quadratically with game length.
 * - No server-side model fallbacks: a silent switch to another model would
 *   contaminate the data. A refusal is logged as the model's own turn instead.
 */
export class AnthropicProvider implements Provider {
  readonly id = 'anthropic'
  readonly envVars = ['ANTHROPIC_API_KEY'] as const
  readonly envVar = 'ANTHROPIC_API_KEY'
  readonly reasoningFidelity = 'summary' as const

  isConfigured(): boolean {
    return resolveKey(this.envVars) !== null
  }

  createSession(model: string, opts: SessionOptions): Session {
    const apiKey = resolveKey(this.envVars)
    if (!apiKey) throw new ProviderError(this.id, `set ${this.envVar}`)
    return new AnthropicSession(apiKey, model, opts)
  }
}

class AnthropicSession implements Session {
  private readonly client: Anthropic
  private readonly messages: Anthropic.MessageParam[] = []
  private usage: TokenUsage = ZERO_USAGE
  /** tool_use ids from the last turn, still owed a result. */
  private owed: string[] = []
  private readonly model: string
  private readonly opts: SessionOptions

  constructor(apiKey: string, model: string, opts: SessionOptions) {
    this.model = model
    this.opts = opts
    // Pinned so an ambient ANTHROPIC_BASE_URL cannot silently redirect traffic.
    this.client = new Anthropic({ apiKey, baseURL: 'https://api.anthropic.com', maxRetries: 3 })
  }

  async send(userContent: string, signal?: AbortSignal): Promise<Turn> {
    const userMessage: Anthropic.MessageParam = {
      role: 'user',
      content: composeUserContent(this.owed, userContent),
    }

    const response = await this.client.messages.create(
      {
        model: this.model,
        max_tokens: this.opts.maxTokens ?? 16000,
        thinking: { type: 'adaptive', display: 'summarized' },
        ...(this.opts.effort ? { output_config: { effort: this.opts.effort } } : {}),
        cache_control: { type: 'ephemeral' },
        system: this.opts.system,
        tools: this.opts.tools.map((t) => ({
          name: t.name,
          description: t.description,
          input_schema: t.parameters as Anthropic.Tool.InputSchema,
        })),
        messages: [...this.messages, userMessage],
      },
      { signal },
    )

    // Commit only after success, so a failed request leaves the history
    // untouched and the same briefing can be resent. The assistant content goes
    // back whole, thinking blocks included, as the API requires.
    this.messages.push(userMessage, { role: 'assistant', content: response.content })
    this.owed = response.content.filter((b) => b.type === 'tool_use').map((b) => b.id)

    const thoughts: string[] = []
    const texts: string[] = []
    let toolCall: Turn['toolCall'] = null
    for (const block of response.content) {
      if (block.type === 'thinking' && block.thinking) thoughts.push(block.thinking)
      else if (block.type === 'text' && block.text) texts.push(block.text)
      else if (block.type === 'tool_use' && !toolCall) {
        const input = block.input
        toolCall =
          input !== null && typeof input === 'object' && !Array.isArray(input)
            ? { name: block.name, arguments: input as Record<string, unknown> }
            : null
      }
    }

    const turnUsage: TokenUsage = {
      input: response.usage.input_tokens,
      output: response.usage.output_tokens,
      cacheRead: response.usage.cache_read_input_tokens ?? 0,
      cacheWrite: response.usage.cache_creation_input_tokens ?? 0,
    }
    this.usage = addUsage(this.usage, turnUsage)

    let text = texts.length > 0 ? texts.join('\n') : null
    if (response.stop_reason === 'refusal') {
      toolCall = null
      text = `[model declined: ${response.stop_details?.category ?? 'unspecified'}]`
    }

    return {
      responseId: response.id ?? null,
      reasoning: thoughts.length > 0 ? thoughts.join('\n\n') : null,
      reasoningAvailable: true,
      text,
      toolCall,
      usage: turnUsage,
      stopReason: response.stop_reason ?? null,
      servedModel: response.model,
    }
  }

  totals(): TokenUsage {
    return this.usage
  }
}

/**
 * The next user turn, with every outstanding tool call answered first. The API
 * requires the result of the last submit_action in the very next message.
 */
export function composeUserContent(
  owed: readonly string[],
  userContent: string,
): string | Anthropic.ContentBlockParam[] {
  if (owed.length === 0) return userContent
  return [
    ...owed.map((id, i) => ({
      type: 'tool_result' as const,
      tool_use_id: id,
      content: i === 0 ? ACTION_RECEIVED : ACTION_IGNORED,
    })),
    { type: 'text' as const, text: userContent },
  ]
}

// Neutral on purpose: the engine's verdict (accepted, or why not) is in the
// text that follows, so the tool result must not claim the action was used.
export const ACTION_RECEIVED = 'Received.'
export const ACTION_IGNORED = 'Ignored: only the first submit_action call in a turn is used.'
