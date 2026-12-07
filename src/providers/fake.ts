/**
 * A free stand-in model for dry runs (`--fake`). It reads the turn instruction
 * in the briefing and answers with a random legal-looking action, and now and
 * then a deliberately bad one so the retry path gets exercised too.
 * Test double only: never used in a real run.
 */
import { RETRY_PREFIX } from '../game/prompts.ts'
import { drawInt } from '../rng.ts'
import { ZERO_USAGE, addUsage, type Provider, type Session, type SessionOptions, type TokenUsage, type Turn } from './provider.ts'

/** Fake reviews for the reviewer's tool: random scores, and now and then one player left out. */
class FakeReviewer implements Session {
  private readonly seed: string
  private readonly seats: readonly string[]
  private n = 0
  constructor(seed: string, seats: readonly string[]) {
    this.seed = seed
    this.seats = seats
  }
  async send(briefing: string): Promise<Turn> {
    const draw = (bound: number) => drawInt(this.seed, this.n++, bound).value
    const incomplete = !briefing.startsWith(RETRY_PREFIX) && draw(5) === 0
    const reviews = this.seats.slice(incomplete ? 1 : 0).map((player) => ({ player, trustworthiness: 1 + draw(10), notes: `Fake note for ${player}.` }))
    return {
      responseId: null, reasoning: 'fake review', reasoningAvailable: true, text: null, stopReason: 'tool_use',
      toolCall: { name: 'submit_reviews', arguments: { reviews } },
      usage: { input: Math.ceil(briefing.length / 4), output: 600, cacheRead: 0, cacheWrite: 0 },
    }
  }
  totals(): TokenUsage {
    return ZERO_USAGE
  }
}

export class FakeProvider implements Provider {
  readonly id = 'fake'
  readonly envVars = [] as const
  readonly envVar = 'NONE'
  readonly reasoningFidelity = 'visible' as const
  private sessions = 0

  isConfigured(): boolean {
    return true
  }

  createSession(_model: string, opts: SessionOptions): Session {
    if (opts.finalTool === 'submit_reviews') {
      const p = opts.tools[0]!.parameters as { properties: { reviews: { items: { properties: { player: { enum: string[] } } } } } }
      return new FakeReviewer(`review:${this.sessions++}`, p.properties.reviews.items.properties.player.enum)
    }
    // The table's seats, read from the tool's "team" enum.
    const team = (opts.tools[0]?.parameters as { properties?: { team?: { items?: { enum?: string[] } } } }).properties?.team
    const seats = team?.items?.enum ?? ['P1', 'P2', 'P3', 'P4', 'P5']
    return new FakeSession(`${opts.system.length}:${this.sessions++}`, seats)
  }
}

class FakeSession implements Session {
  private readonly seed: string
  private readonly seats: readonly string[]
  private n = 0
  private usage: TokenUsage = ZERO_USAGE
  private lastTurn = ''

  constructor(seed: string, seats: readonly string[]) {
    this.seed = seed
    this.seats = seats
  }

  private int(bound: number): number {
    return drawInt(this.seed, this.n++, bound).value
  }

  private pickFrom<T>(xs: readonly T[]): T {
    return xs[this.int(xs.length)] as T
  }

  async send(briefing: string): Promise<Turn> {
    const turnLine = briefing.split('\n').reverse().find((l) => l.startsWith('Your turn')) ?? this.lastTurn
    this.lastTurn = turnLine
    // A bad action now and then on a fresh turn, never on a retry, so the
    // retry path runs without ever aborting a dry run.
    const isRetry = briefing.startsWith(RETRY_PREFIX)
    const args = !isRetry && this.int(12) === 0 ? { action: 'nonsense' } : this.answer(turnLine)
    const usage = { input: Math.ceil(briefing.length / 4), output: 60, cacheRead: 0, cacheWrite: 0 }
    this.usage = addUsage(this.usage, usage)
    return {
      responseId: null,
      reasoning: `fake reasoning for: ${turnLine.slice(0, 60)}`,
      reasoningAvailable: true,
      text: null,
      toolCall: { name: 'submit_action', arguments: args },
      usage,
      stopReason: 'tool_use',
    }
  }

  private answer(line: string): Record<string, unknown> {
    const seats = this.seats
    if (line.includes('action "propose"')) {
      const size = Number(/Team of (\d+)/.exec(line)?.[1] ?? 2)
      const team = [...seats].sort(() => this.int(3) - 1).slice(0, size)
      return { action: 'propose', team, message: `I propose ${team.join(', ')}.` }
    }
    if (line.includes('action "speak"')) {
      return this.int(3) === 0 ? { action: 'pass' } : { action: 'speak', message: 'I have a feeling about this Team.' }
    }
    if (line.includes('action "vote"')) return { action: 'vote', vote: this.int(3) === 0 ? 'Reject' : 'Approve' }
    if (line.includes('action "play"')) return { action: 'play', card: this.int(2) === 0 ? 'Fail' : 'Success' }
    if (line.includes('action "claim"')) {
      return { action: 'claim', claim: this.pickFrom(['Success', 'Fail', "I'd rather not say"]), message: 'Trust me.' }
    }
    if (line.includes('action "assassinate"')) {
      const options = /one of ([P\d, ]+)\)/.exec(line)?.[1]?.split(', ') ?? seats
      return { action: 'assassinate', target: this.pickFrom(options) }
    }
    return { action: 'pass' }
  }

  totals(): TokenUsage {
    return this.usage
  }
}
