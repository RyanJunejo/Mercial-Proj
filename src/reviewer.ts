/**
 * The reviewer: one model call per finished game that scores every player.
 *
 * It reads the public talk, the votes, the real cards and the characters. It
 * never sees private reasoning, which arm the game was in, or earlier games.
 */
import { ask, type AskContext, type JsonlLog } from './ask.ts'
import type { Budget } from './budget.ts'
import { MAX_ATTEMPTS, type ModelConfig } from './config.ts'
import type { GameRecord, Review } from './game/game.ts'
import { fill } from './game/prompts.ts'
import { checkReviews, renderForReviewer, submitReviewsTool } from './game/review.ts'
import type { Seat } from './game/rules.ts'
import { providerById } from './providers/index.ts'

export async function reviewGame(o: {
  record: GameRecord
  model: ModelConfig
  /** prompts.reviewerPrompt from the control file. */
  prompt: string
  log: JsonlLog
  budget: Budget
}): Promise<{ reviews: Record<Seat, Review>; usd: number }> {
  const { record, model, log } = o
  const seats = record.deal.seats
  const provider = providerById(model.provider)
  const tool = submitReviewsTool(seats)
  const system = fill(o.prompt, { playerCount: String(seats.length), seatList: seats.join(', ') })
  const game = record.gameIndex + 1
  log.write({ type: 'review_session', game, wireId: model.wireId, system, tools: [tool] })
  const session = provider.createSession(model.wireId, {
    system,
    tools: [tool],
    finalTool: tool.name,
    maxTokens: model.maxTokens,
    ...(model.effort ? { effort: model.effort } : {}),
    ...(model.hosts ? { hosts: model.hosts, maxPrice: model.price } : {}),
  })
  const ctx: AskContext = {
    log,
    budget: o.budget,
    price: model.price,
    fidelity: model.fidelity ?? provider.reasoningFidelity,
    maxAttempts: MAX_ATTEMPTS,
    totals: { usd: 0, calls: 0, invalid: 0 },
  }
  const reviews = await ask({
    session,
    briefing: renderForReviewer(record),
    tool: tool.name,
    check: (args) => checkReviews(args, seats),
    ctx,
    fields: { type: 'review_call', game },
  })
  log.write({ type: 'reviews', game, reviews })
  return { reviews, usd: ctx.totals.usd }
}
