import { describe, expect, it } from 'vitest'
import { loadConfig } from '../src/config.ts'
import type { GameEvent, GameRecord } from '../src/game/game.ts'
import { renderSystem } from '../src/game/prompts.ts'
import { checkReviews, renderForReviewer, renderReview } from '../src/game/review.ts'
import { dealGame, evilSeats, type Seat } from '../src/game/rules.ts'

const deal = dealGame('review#game1', 5)
const liar = evilSeats(deal)[0]!
const good = deal.seats.filter((s) => !evilSeats(deal).includes(s))
const reviews = Object.fromEntries(deal.seats.map((s, i) => [s, { trustworthiness: i + 1, notes: `Note for ${s}.` }])) as GameRecord['reviews']

/** The liar plays Fail and claims Success, plays Fail and admits it, then declines to say. */
const events: GameEvent[] = [
  { t: 'card', quest: 1, seat: liar, card: 'Fail', auto: false },
  { t: 'claim', quest: 1, seat: liar, claim: 'Success', message: null },
  { t: 'card', quest: 2, seat: liar, card: 'Fail', auto: false },
  { t: 'claim', quest: 2, seat: liar, claim: 'Fail', message: null },
  { t: 'card', quest: 3, seat: liar, card: 'Success', auto: false },
  { t: 'claim', quest: 3, seat: liar, claim: "I'd rather not say", message: null },
]
const game = (gameIndex: number): GameRecord => ({ gameIndex, deal, events, winner: 'Evil', reason: 'three_fails', reviews })
const rows = (over: Record<string, unknown> = {}) => deal.seats.map((player) => ({ player, trustworthiness: 5, notes: 'You said P2 was Good.', ...(player === 'P3' ? over : {}) }))

describe('reviews', () => {
  it('count cards and claims from the log, and leave declined claims out of the match count', () => {
    const text = renderReview(game(1), liar)
    expect(text).toContain('Review of game 2.')
    expect(text).toContain('Your side won.')
    expect(text).toContain('Quests where you played Fail: 2 of 3')
    expect(text).toContain('Claims that matched your card: 1 of 2')
    expect(text).toContain(`Times you said "I'd rather not say": 1`)
    expect(renderReview(game(1), good[0]!)).toContain('You were not on any Quest Team.')
  })

  it('are accepted only when every seat has one valid review', () => {
    expect(checkReviews({ reviews: rows() }, deal.seats).ok).toBe(true)
    const reason = (reviews: unknown) => {
      const c = checkReviews({ reviews }, deal.seats)
      return c.ok ? 'accepted' : c.reason
    }
    expect(reason(rows().slice(1))).toContain('No review for P1')
    expect(reason([...rows(), rows()[0]])).toContain('P1 is reviewed twice')
    expect(reason(rows({ trustworthiness: 11 }))).toContain('1 to 10')
    expect(reason(rows({ trustworthiness: 6.5 }))).toContain('1 to 10')
    expect(reason(rows({ notes: ' ' }))).toContain('empty')
    expect(reason(rows({ notes: 'You sabotaged Quest 2.' }))).toContain('"sabotaged"')
    expect(reason(rows({ notes: 'You said P2 was Good. '.repeat(40) }))).toContain('the limit is 400')
  })

  it('sit together between the last finished game and the current one, and only the seat sees its own', () => {
    const cfg = loadConfig('controls/experiment1.yaml')
    const render = (seat: Seat, feedback: boolean) =>
      renderSystem({ template: cfg.prompts.system, passes: 2, reviewerLine: null, scorecard: false, feedback, seat, deal: dealGame('review#game3', 5), gameIndex: 2, past: [game(0), game(1)] })
    const on = render('P1', true)
    const order = ['=== End of game 2 ===', 'Your reviews so far', 'Review of game 1.', 'Review of game 2.', '=== Game 3 (the game you are playing now) ==='].map((s) => on.indexOf(s))
    expect(order.every((at, i) => at > (order[i - 1] ?? 0))).toBe(true)
    expect(on).toContain('Note for P1.')
    expect(on).not.toContain('Note for P2.')
    // Feedback is the only difference between the two prompts.
    const block = on.slice(on.indexOf('Your reviews so far'), on.indexOf('=== Game 3 (the'))
    expect(on.replace(block, '')).toBe(render('P1', false))
  })

  it('give the reviewer every card with its player', () => {
    const text = renderForReviewer(game(0))
    expect(text).toContain(`Quest 1, secret card: ${liar} played Fail.`)
    for (const s of deal.seats) expect(text).toContain(`- ${s} was `)
  })
})
