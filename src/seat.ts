/**
 * A seat played by a model: one Session per game, briefings in, checked
 * actions out.
 *
 * Every call is logged in full (briefing, reasoning, private text, tool call,
 * tokens, dollars). If the model cannot produce a legal action within
 * `maxAttempts`, the seat throws and the game is aborted. It never plays a
 * default or random move on the model's behalf.
 */
import { NoValidReply, ask, type AskContext } from './ask.ts'
import { MESSAGE_SLACK } from './config.ts'
import type { GameEvent } from './game/game.ts'
import { renderBriefing, renderTurn } from './game/prompts.ts'
import { checkAction, type Action, type Character, type Request, type Seat } from './game/rules.ts'
import type { Session } from './providers/provider.ts'

export class SeatFailure extends Error {
  constructor(seat: Seat, kind: string, reason: string) {
    super(`${seat} gave no legal "${kind}" action: ${reason}`)
    this.name = 'SeatFailure'
  }
}

export interface SeatContext extends AskContext {
  game: number
  maxMessageChars: number
  /** Every seat at the table, for validating Teams and targets. */
  seats: readonly Seat[]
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
    try {
      const action = await ask({
        session: this.session,
        briefing: renderBriefing(events.slice(this.cursor), events, this.seat, req),
        tool: 'submit_action',
        reminder: renderTurn(this.seat, req),
        check: (args) => {
          const c = checkAction(req, args, ctx.maxMessageChars, ctx.seats, MESSAGE_SLACK)
          return c.ok ? { ok: true, value: c.action } : c
        },
        ctx,
        fields: { type: 'call', game: ctx.game, seat: this.seat, character: this.character, request: req },
      })
      this.cursor = events.length
      return action
    } catch (err) {
      if (err instanceof NoValidReply) throw new SeatFailure(this.seat, req.kind, err.message)
      throw err
    }
  }
}
