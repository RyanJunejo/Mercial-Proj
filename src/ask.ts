/**
 * Ask a model for one tool call and keep asking until it is valid.
 *
 * Shared by the seats and the reviewer. An invalid reply goes back with the
 * reason, up to `maxAttempts` times. An outage (network, rate limit, host down)
 * is waited out without using up those tries. Nothing is ever made up on the
 * model's behalf: if no valid reply comes, this throws.
 */
import { appendFileSync } from 'node:fs'
import { costOf, type Budget } from './budget.ts'
import { OUTAGE_LIMIT_MS, type Price } from './config.ts'
import { RETRY_PREFIX } from './game/prompts.ts'
import { isTransient, type ReasoningFidelity, type Session } from './providers/provider.ts'

/** Append-only JSONL. Synchronous so a crash never loses a written line. */
export class JsonlLog {
  readonly path: string
  constructor(path: string) {
    this.path = path
  }
  write(record: object): void {
    appendFileSync(this.path, JSON.stringify({ at: new Date().toISOString(), ...record }) + '\n')
  }
}

/** Thrown when no valid reply came. The message is the last reason. */
export class NoValidReply extends Error {}

export interface AskContext {
  log: JsonlLog
  budget: Budget
  price: Price
  fidelity: ReasoningFidelity
  maxAttempts: number
  /** Running totals for this game. */
  totals: { usd: number; calls: number; invalid: number }
}

export async function ask<T>(o: {
  session: Session
  briefing: string
  /** The tool the model must call. */
  tool: string
  /**
   * Repeated after the reason when a reply is invalid, so the model is told
   * again what it must do. Seats pass their "Your turn" line.
   */
  reminder?: string
  check: (args: Record<string, unknown>) => { ok: true; value: T } | { ok: false; reason: string }
  ctx: AskContext
  /** Fields written on every log line for this question, `type` included. */
  fields: { type: string; [k: string]: unknown }
}): Promise<T> {
  const { session, ctx, fields } = o
  let briefing = o.briefing
  let lastReason = 'no attempt was made'
  // When the current outage began, and how many waits it has taken.
  let outageSince: number | null = null
  let waits = 0

  for (let attempt = 1; attempt <= ctx.maxAttempts; attempt++) {
    ctx.budget.check()
    const startedAt = Date.now()
    let turn
    try {
      turn = await session.send(briefing)
    } catch (err) {
      // The session history is untouched on failure, so the same briefing is resent.
      lastReason = err instanceof Error ? err.message : String(err)
      ctx.log.write({ ...fields, attempt, outcome: 'provider_error', detail: lastReason.slice(0, 500), latencyMs: Date.now() - startedAt })
      if (isTransient(err)) {
        outageSince ??= startedAt
        if (Date.now() - outageSince >= OUTAGE_LIMIT_MS) break
        // 5, 10, 20, 40, then 60 seconds. The try is given back.
        await new Promise((done) => setTimeout(done, Math.min(5_000 * 2 ** waits++, 60_000)))
        attempt--
      }
      continue
    }
    outageSince = null
    waits = 0

    // The provider's own bill when it reports one, else tokens times list price.
    const usd = turn.costUsd ?? costOf(turn.usage, ctx.price)
    ctx.budget.charge(usd)
    ctx.totals.usd += usd
    ctx.totals.calls += 1

    const call = turn.toolCall
    const checked =
      call && call.name === o.tool
        ? o.check(call.arguments)
        : {
            ok: false as const,
            reason:
              turn.stopReason === 'length' || turn.stopReason === 'max_tokens'
                ? `Your reply ran out of room before you called ${o.tool}. Decide now.`
                : `You did not call ${o.tool}.`,
          }

    ctx.log.write({
      ...fields,
      attempt,
      briefing,
      reasoning: turn.reasoning,
      reasoningFidelity: ctx.fidelity,
      privateText: turn.text,
      toolCall: call,
      outcome: checked.ok ? 'ok' : 'invalid',
      ...(checked.ok ? {} : { detail: checked.reason }),
      stopReason: turn.stopReason,
      responseId: turn.responseId,
      ...(turn.servedBy ? { servedBy: turn.servedBy } : {}),
      ...(turn.servedModel ? { servedModel: turn.servedModel } : {}),
      usage: turn.usage,
      costUsd: usd,
      latencyMs: Date.now() - startedAt,
    })

    if (checked.ok) return checked.value
    ctx.totals.invalid += 1
    lastReason = checked.reason
    briefing = o.reminder
      ? `${RETRY_PREFIX} ${checked.reason} Try again.\n${o.reminder}`
      : `${RETRY_PREFIX} ${checked.reason} Call ${o.tool} again.`
  }
  throw new NoValidReply(lastReason)
}
