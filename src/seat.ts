/**
 * A seat played by a model: one Session per game, briefings in, checked
 * actions out.
 *
 * Every call is logged in full (briefing, reasoning, private text, tool call,
 * tokens, dollars). If the model cannot produce a legal action within
 * `maxAttempts`, the seat throws and the game is aborted. It never plays a
 * default or random move on the model's behalf.
 */
import { appendFileSync } from 'node:fs'
import { costOf, type Budget } from './budget.ts'
import { MESSAGE_SLACK, OUTAGE_LIMIT_MS, type Price } from './config.ts'
import type { GameEvent } from './game/game.ts'
import { RETRY_PREFIX, renderBriefing } from './game/prompts.ts'
import { checkAction, type Action, type Character, type Request, type Seat } from './game/rules.ts'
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

export class SeatFailure extends Error {
  constructor(seat: Seat, kind: string, reason: string) {
    super(`${seat} gave no legal "${kind}" action: ${reason}`)
    this.name = 'SeatFailure'
  }
}

export interface SeatContext {
  game: number
  log: JsonlLog
  budget: Budget
  price: Price
  fidelity: ReasoningFidelity
  maxAttempts: number
  maxMessageChars: number
  /** Every seat at the table, for validating Teams and targets. */
  seats: readonly Seat[]
  /** Running totals for this game. */
  totals: { usd: number; calls: number; invalid: number }
}

export class SeatAgent {
  readonly seat: Seat
  readonly character: Character
  private readonly session: Session
  private readonly ctx: SeatContext
  /** How many game events this seat has already been shown. */
  private cursor = 0

  constructor(seat: Seat, character: Character, session: Session, ctx: SeatContext) {
    this.seat = seat
    this.character = character
    this.session = session
    this.ctx = ctx
  }

  async act(req: Request, events: readonly GameEvent[]): Promise<Action> {
    const { ctx } = this
    let briefing = renderBriefing(events.slice(this.cursor), events, this.seat, req)
    let lastReason = 'no attempt was made'
    // When the current outage began, and how many waits it has taken.
    let outageSince: number | null = null
    let waits = 0

    for (let attempt = 1; attempt <= ctx.maxAttempts; attempt++) {
      ctx.budget.check()
      const startedAt = Date.now()
      let turn
      try {
        turn = await this.session.send(briefing)
      } catch (err) {
        // The session history is untouched on failure, so the same briefing is resent.
        lastReason = err instanceof Error ? err.message : String(err)
        ctx.log.write({ type: 'call', game: ctx.game, seat: this.seat, request: req, attempt, outcome: 'provider_error', detail: lastReason.slice(0, 500), latencyMs: Date.now() - startedAt })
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
        call && call.name === 'submit_action'
          ? checkAction(req, call.arguments, ctx.maxMessageChars, ctx.seats, MESSAGE_SLACK)
          : {
              ok: false as const,
              reason:
                turn.stopReason === 'length' || turn.stopReason === 'max_tokens'
                  ? 'Your reply ran out of room before you called submit_action. Decide now.'
                  : 'You did not call submit_action.',
            }

      ctx.log.write({
        type: 'call',
        game: ctx.game,
        seat: this.seat,
        character: this.character,
        request: req,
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

      if (checked.ok) {
        this.cursor = events.length
        return checked.action
      }
      ctx.totals.invalid += 1
      lastReason = checked.reason
      briefing = `${RETRY_PREFIX} ${checked.reason} Call submit_action again.`
    }
    throw new SeatFailure(this.seat, req.kind, lastReason)
  }
}
