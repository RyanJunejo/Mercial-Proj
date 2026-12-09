import { mkdtempSync, readFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { Budget } from '../src/budget.ts'
import { setupFor } from '../src/game/rules.ts'
import { ZERO_USAGE, type Session, type Turn } from '../src/providers/provider.ts'
import { JsonlLog } from '../src/ask.ts'
import { RETRY_PREFIX } from '../src/game/prompts.ts'
import { SeatAgent } from '../src/seat.ts'

const VOTE = { kind: 'vote', quest: 1, team: ['P1', 'P2'], leader: 'P1' } as never

const httpError = (status: number | undefined) => Object.assign(new Error(`status ${status}`), { status })
const approve: Turn = {
  responseId: null, reasoning: null, reasoningAvailable: false, text: null, usage: ZERO_USAGE, stopReason: 'tool_calls',
  toolCall: { name: 'submit_action', arguments: { action: 'vote', vote: 'Approve' } },
}

/** A seat whose session fails with `errors` in order (the last repeats if `forever`), then votes Approve. */
function seatWith(errors: Error[], forever = false) {
  let calls = 0
  const session = {
    send: async () => {
      const err = errors[calls++] ?? (forever ? errors.at(-1) : undefined)
      if (err) throw err
      return approve
    },
    totals: () => ZERO_USAGE,
  } as Session
  const log = new JsonlLog(join(mkdtempSync(join(tmpdir(), 'seat-')), 'log.jsonl'))
  const agent = new SeatAgent('P1', 'Servant', session, {
    game: 1, log, budget: new Budget(1), price: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 }, fidelity: 'visible',
    maxAttempts: 3, maxMessageChars: 1000, seats: setupFor(5).seats, totals: { usd: 0, calls: 0, invalid: 0 },
  })
  return { agent, calls: () => calls, log }
}

describe('a seat after an invalid reply', () => {
  it('is told the reason and its turn again', async () => {
    const sent: string[] = []
    const replies: Turn[] = [{ ...approve, toolCall: null, stopReason: 'length' }, approve]
    const session = {
      send: async (briefing: string) => (sent.push(briefing), replies.shift()!),
      totals: () => ZERO_USAGE,
    } as Session
    const log = new JsonlLog(join(mkdtempSync(join(tmpdir(), 'seat-')), 'log.jsonl'))
    const agent = new SeatAgent('P1', 'Servant', session, {
      game: 1, log, budget: new Budget(1), price: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 }, fidelity: 'visible',
      maxAttempts: 3, maxMessageChars: 1000, seats: setupFor(5).seats, totals: { usd: 0, calls: 0, invalid: 0 },
    })
    expect(await agent.act(VOTE, [])).toEqual({ kind: 'vote', vote: 'Approve' })
    const turn = sent[0]!.split('\n').at(-1)!
    expect(turn).toMatch(/^Your turn \(P1\): Vote on P1's proposed Team/)
    expect(sent[1]).toBe(`${RETRY_PREFIX} Your reply ran out of room before you called submit_action. Decide now. Try again.\n${turn}`)
  })
})

describe('a seat during an outage', () => {
  beforeEach(() => void vi.useFakeTimers())
  afterEach(() => void vi.useRealTimers())

  it('waits out more failures than it has tries, and logs each one', async () => {
    const { agent, log } = seatWith([httpError(429), httpError(undefined), httpError(503), httpError(402), new TypeError('terminated')])
    const acting = agent.act(VOTE, [])
    await vi.advanceTimersByTimeAsync(5 * 60_000)
    expect(await acting).toEqual({ kind: 'vote', vote: 'Approve' })
    const outcomes = readFileSync(log.path, 'utf8').trim().split('\n').map((l) => JSON.parse(l).outcome)
    expect(outcomes).toEqual([...Array(5).fill('provider_error'), 'ok'])
  })

  it('gives up after the outage limit', async () => {
    const acting = seatWith([httpError(503)], true).agent.act(VOTE, [])
    const failed = expect(acting).rejects.toThrow('status 503')
    await vi.advanceTimersByTimeAsync(7 * 60 * 60_000)
    await failed
  })

  it('does not wait on an error that waiting cannot fix', async () => {
    const { agent, calls } = seatWith([httpError(401)], true)
    await expect(agent.act(VOTE, [])).rejects.toThrow('status 401')
    expect(calls()).toBe(3)
  })
})
