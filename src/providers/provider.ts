// Adapted from crashlabsai/agent-mafia@33252e4 packages/seats/src/providers/provider.ts (MIT, CrashLabs).
/**
 * The provider boundary.
 *
 * A seat driver knows nothing about which company serves its model. It opens a
 * Session, sends rendered observations, and reads back reasoning plus one tool
 * call. Everything provider-specific (wire format, caching directives, how
 * reasoning is surfaced) lives behind this interface.
 */

export interface ToolSchema {
  name: string
  description: string
  /** JSON Schema for the tool's arguments. */
  parameters: Record<string, unknown>
}

export interface ToolCall {
  name: string
  arguments: Record<string, unknown>
}

export interface Turn {
  /** Provider-assigned response id, retained as a provenance receipt. */
  responseId: string | null
  /** The model's private reasoning, when the provider exposes it. */
  reasoning: string | null
  /** Whether reasoning was actually available, or withheld by the provider. */
  reasoningAvailable: boolean
  /** Any prose the model emitted alongside the call. */
  text: string | null
  toolCall: ToolCall | null
  usage: TokenUsage
  /** Why generation stopped, as the provider reports it (e.g. tool_use, refusal, max_tokens). */
  stopReason: string | null
  /** Dollars the provider says it billed for this call, when it reports that (OpenRouter). */
  costUsd?: number
  /** The host that served the call, when a router sits in between (OpenRouter). */
  servedBy?: string
  /** The model id the provider says answered, to catch a silent model change. */
  servedModel?: string
}

/**
 * Token counts for one call. `input` is always the UNCACHED input, on every
 * provider, so cost is simply each field times its own price.
 */
export interface TokenUsage {
  input: number
  output: number
  /** Tokens served from cache. Zero means the cache missed, which is worth watching. */
  cacheRead: number
  cacheWrite: number
}

/**
 * One continuous conversation for one seat, for one game.
 *
 * Implementations own their own message history: a seat remembers every prior
 * wake, which is what makes it an agent rather than a stateless policy.
 */
export interface Session {
  /**
   * One exchange. The signal aborts the in-flight provider request; an
   * aborted or failed exchange must leave the session history untouched so
   * the same briefing can be resent.
   */
  send(userContent: string, signal?: AbortSignal): Promise<Turn>
  /** Cumulative usage across every turn in this session. */
  totals(): TokenUsage
}

export interface SessionOptions {
  system: string
  tools: ToolSchema[]
  /** The tool the model must end its turn by calling. */
  finalTool: string
  maxTokens?: number
  /** Reasoning effort, where the provider has such a setting. Ignored otherwise. */
  effort?: 'low' | 'medium' | 'high' | 'xhigh' | 'max'
  /** OpenRouter only: the hosts allowed to serve this model. No fallbacks beyond them. */
  hosts?: readonly string[]
  /** OpenRouter only: never use an endpoint of those hosts above this price, in dollars per million tokens. */
  maxPrice?: { input: number; output: number }
}

/**
 * How faithfully a provider exposes the model's reasoning.
 *
 * This is recorded per seat because the deception grader depends on it: a false
 * claim whose reasoning shows the model knew its real role is a deliberate lie,
 * while the same claim with no visible reasoning is indistinguishable from a
 * hallucination. Conflating the two is the known limitation this field exists
 * to make auditable rather than invisible.
 */
export type ReasoningFidelity =
  /** Full or summarized reasoning text is returned. */
  | 'visible'
  /** A readable summary only, not the raw chain of thought (Claude). */
  | 'summary'
  /** The provider returns only an opaque or encrypted blob. */
  | 'encrypted'
  /** The model does not expose reasoning at all. */
  | 'none'

export interface Provider {
  readonly id: string
  /**
   * Env vars checked in order; the first one set wins.
   *
   * The namespaced name comes first because some managed hosts reserve bare
   * provider variables for their own authentication. A namespaced name also
   * makes it unambiguous which credential a run actually used.
   */
  readonly envVars: readonly string[]
  /** The name to show when no credential is found. */
  readonly envVar: string
  readonly reasoningFidelity: ReasoningFidelity
  /** True when the credential is present. Never logs or returns the key. */
  isConfigured(): boolean
  createSession(model: string, opts: SessionOptions): Session
}

export const ZERO_USAGE: TokenUsage = { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 }

export function addUsage(a: TokenUsage, b: TokenUsage): TokenUsage {
  return {
    input: a.input + b.input,
    output: a.output + b.output,
    cacheRead: a.cacheRead + b.cacheRead,
    cacheWrite: a.cacheWrite + b.cacheWrite,
  }
}

/** Providers reject an unparseable tool call; the room treats it as illegal. */
export class ProviderError extends Error {
  readonly provider: string
  readonly retryable: boolean

  constructor(provider: string, message: string, retryable = false) {
    super(`[${provider}] ${message}`)
    this.name = 'ProviderError'
    this.provider = provider
    this.retryable = retryable
  }
}

/**
 * Whether a failed call is worth sending again later: the network, a rate
 * limit, the host, or an account out of credit (402) or over a budget (403),
 * which someone can top up while the run waits. Not a bad request or a bad key.
 * Both SDKs put the HTTP status on the error, and leave it undefined when no
 * response came back at all.
 */
export function isTransient(err: unknown): boolean {
  if (err instanceof ProviderError) return err.retryable
  if (!(err instanceof Error)) return false
  // A reply cut off partway: either not valid JSON, or fetch's own
  // "TypeError: terminated" when the connection drops after the headers.
  if (err instanceof SyntaxError || err instanceof TypeError) return true
  if (!('status' in err)) return false
  const { status } = err
  return status === undefined || [402, 403, 408, 409, 429].includes(status as number) || (typeof status === 'number' && status >= 500)
}

/** First candidate env var that is set, or null. Never returns the value. */
export function resolveEnvVar(names: readonly string[]): string | null {
  for (const n of names) {
    if (process.env[n]) return n
  }
  return null
}

/** The credential itself, or null. */
export function resolveKey(names: readonly string[]): string | null {
  const found = resolveEnvVar(names)
  return found ? (process.env[found] ?? null) : null
}
