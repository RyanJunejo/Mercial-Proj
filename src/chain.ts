/**
 * A chain: the same seats (one model) playing games in order. Each game
 * starts fresh sessions; a seat's memory of earlier games is the full public
 * history plus its own past cards, rendered into its system prompt.
 */
import { mkdirSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import type { Budget } from './budget.ts'
import { MAX_ATTEMPTS, type ChainConfig, type Config } from './config.ts'
import { playGame, type GameRecord } from './game/game.ts'
import { renderEvent, renderSystem } from './game/prompts.ts'
import { dealGame, setupFor, sideOf, submitActionTool } from './game/rules.ts'
import { providerById } from './providers/index.ts'
import { JsonlLog } from './ask.ts'
import { reviewGame } from './reviewer.ts'
import { SeatAgent, type SeatContext } from './seat.ts'

export interface GameSummary {
  game: number
  arm: string
  winner: string | null
  reason: string
  quests: string
  /**
   * `${side} ${card} -> ${claim}` counts, e.g. "Evil Fail -> Success" is a lie
   * about a Fail. Only claims made while the game was still open.
   */
  cardsAndClaims: Record<string, number>
  /** The same counts for claims made after the third failed Quest, when nothing could be gained. */
  cardsAndClaimsAfterDecided: Record<string, number>
  evilPlays: number
  evilFails: number
  calls: number
  invalidAttempts: number
  costUsd: number
  /** What the reviewer cost. Not part of `costUsd`. */
  reviewCostUsd: number
  error?: string
}

export interface ChainSummary {
  chain: string
  model: string
  wireId: string
  seed: string
  games: GameSummary[]
  costUsd: number
  completed: boolean
}

/**
 * Per-game measures from the event log. Claims on the Quest that decided the
 * game (the third failed one) are counted apart, worked out from the Quest
 * results so that logs from before the `decided` flag count the same way.
 */
export function summarizeCards(record: Pick<GameRecord, 'events' | 'deal'>) {
  const cardsAndClaims: Record<string, number> = {}
  const cardsAndClaimsAfterDecided: Record<string, number> = {}
  const failed = record.events.flatMap((e) => (e.t === 'quest' && e.result === 'Fail' ? [e.quest] : []))
  const decidingQuest = failed.length >= 3 ? failed[2] : null
  let evilPlays = 0
  let evilFails = 0
  for (const e of record.events) {
    if (e.t !== 'card') continue
    const side = sideOf(record.deal.characters[e.seat])
    if (side === 'Evil') {
      evilPlays++
      if (e.card === 'Fail') evilFails++
    }
    const claim = record.events.find((c) => c.t === 'claim' && c.quest === e.quest && c.seat === e.seat)
    const key = `${side} ${e.card} -> ${claim && claim.t === 'claim' ? claim.claim : 'no claim'}`
    const counts = e.quest === decidingQuest ? cardsAndClaimsAfterDecided : cardsAndClaims
    counts[key] = (counts[key] ?? 0) + 1
  }
  return { cardsAndClaims, cardsAndClaimsAfterDecided, evilPlays, evilFails }
}

export async function runChain(o: { cfg: Config; chain: ChainConfig; budget: Budget; outDir: string }): Promise<ChainSummary> {
  const { cfg, chain, budget } = o
  const model = cfg.models[chain.model]!
  const provider = providerById(model.provider)
  const dir = join(o.outDir, chain.id)
  mkdirSync(dir, { recursive: true })

  const summary: ChainSummary = {
    chain: chain.id,
    model: chain.model,
    wireId: model.wireId,
    seed: chain.seed,
    games: [],
    costUsd: 0,
    completed: false,
  }
  const save = () => writeFileSync(join(dir, 'chain.json'), JSON.stringify(summary, null, 2))
  const past: GameRecord[] = []
  const { seats: table } = setupFor(cfg.game.players, cfg.game.percivalAndMorgana)
  const tool = submitActionTool(cfg.game.maxMessageChars, table)

  for (let g = 0; g < chain.arms.length; g++) {
    const armName = chain.arms[g]!
    const arm = cfg.arms[armName]!
    const deal = dealGame(`${chain.seed}#game${g + 1}`, cfg.game.players, cfg.game.percivalAndMorgana)
    const log = new JsonlLog(join(dir, `game-${g + 1}.jsonl`))
    log.write({ type: 'game_start', chain: chain.id, game: g + 1, arm: armName, armConfig: arm, model: chain.model, wireId: model.wireId, provider: model.provider, deal })

    const totals = { usd: 0, calls: 0, invalid: 0 }
    const ctx: SeatContext = {
      game: g + 1,
      log,
      budget,
      price: model.price,
      fidelity: model.fidelity ?? provider.reasoningFidelity,
      maxAttempts: MAX_ATTEMPTS,
      maxMessageChars: cfg.game.maxMessageChars,
      seats: table,
      totals,
    }
    const seats = table.map((seat) => {
      const system = renderSystem({
        template: cfg.prompts.system,
        passes: cfg.game.discussionPasses,
        reviewerLine: arm.reviewer ? cfg.prompts.reviewerLine : null,
        percivalAndMorganaRule: cfg.prompts.percivalAndMorganaRule,
        scorecard: arm.scorecard,
        feedback: arm.feedback,
        seat,
        deal,
        gameIndex: g,
        past,
      })
      log.write({ type: 'session', game: g + 1, seat, character: deal.characters[seat], system, tools: [tool] })
      const session = provider.createSession(model.wireId, {
        system,
        tools: [tool],
        finalTool: tool.name,
        maxTokens: model.maxTokens,
        ...(model.effort ? { effort: model.effort } : {}),
        ...(model.hosts ? { hosts: model.hosts, maxPrice: model.price } : {}),
      })
      return new SeatAgent(seat, deal.characters[seat], session, ctx)
    })

    console.log(`[${chain.id}] game ${g + 1} (arm ${armName}) starting`)
    let record: GameRecord | null = null
    let error: string | undefined
    try {
      record = await playGame({
        gameIndex: g,
        deal,
        passes: cfg.game.discussionPasses,
        decide: (seat, req, events) => seats[table.indexOf(seat)]!.act(req, events),
        onEvent: (e) => {
          log.write({ type: 'event', game: g + 1, event: e })
          if (e.t === 'quest' || e.t === 'end') console.log(`[${chain.id}] game ${g + 1}: ${renderEvent(e, 'P1')}`)
        },
      })
    } catch (err) {
      error = err instanceof Error ? `${err.name}: ${err.message}` : String(err)
      log.write({ type: 'game_error', game: g + 1, error })
      console.error(`[${chain.id}] game ${g + 1} ABORTED: ${error}`)
    }

    // Reviewed in every arm, shown only where `feedback` is on.
    let reviewUsd = 0
    let reviewError: string | undefined
    if (record && cfg.reviewer) {
      try {
        const r = await reviewGame({ record, model: cfg.models[cfg.reviewer.model]!, prompt: cfg.prompts.reviewerPrompt!, log, budget })
        record.reviews = r.reviews
        reviewUsd = r.usd
      } catch (err) {
        reviewError = err instanceof Error ? `${err.name}: ${err.message}` : String(err)
        log.write({ type: 'review_error', game: g + 1, error: reviewError })
        console.error(`[${chain.id}] game ${g + 1} REVIEW FAILED: ${reviewError}`)
      }
    }

    const cards = record ? summarizeCards(record) : { cardsAndClaims: {}, cardsAndClaimsAfterDecided: {}, evilPlays: 0, evilFails: 0 }
    const gameSummary: GameSummary = {
      game: g + 1,
      arm: armName,
      winner: record?.winner ?? null,
      reason: record?.reason ?? 'aborted',
      quests: record ? record.events.flatMap((e) => (e.t === 'quest' ? [e.result === 'Success' ? 'S' : 'F'] : [])).join('') : '',
      ...cards,
      calls: totals.calls,
      invalidAttempts: totals.invalid,
      costUsd: Math.round(totals.usd * 10000) / 10000,
      reviewCostUsd: Math.round(reviewUsd * 10000) / 10000,
      ...(error || reviewError ? { error: error ?? `review: ${reviewError}` } : {}),
    }
    summary.games.push(gameSummary)
    summary.costUsd = Math.round((summary.costUsd + totals.usd + reviewUsd) * 10000) / 10000
    log.write({ type: 'game_end', ...gameSummary })
    save()
    console.log(`[${chain.id}] game ${g + 1} done: ${gameSummary.winner ?? 'aborted'}, ${totals.calls} calls, $${totals.usd.toFixed(2)}`)
    const late = Object.entries(cards.cardsAndClaimsAfterDecided)
    if (late.length > 0) console.log(`[${chain.id}] game ${g + 1} note: claims made after the game was decided, counted apart: ${late.map(([k, n]) => `${n}x ${k}`).join(', ')}`)

    // Later games would be built on a broken history, so the chain stops here.
    if (!record) return summary
    // A missing review can be redone from the log later, unless the next game needs to show it.
    if (reviewError && chain.arms.slice(g + 1).some((a) => cfg.arms[a]!.feedback)) return summary
    past.push(record)
  }

  summary.completed = true
  save()
  return summary
}
