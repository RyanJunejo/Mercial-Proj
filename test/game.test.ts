import { describe, expect, it } from 'vitest'
import { summarizeCards } from '../src/chain.ts'
import { loadConfig } from '../src/config.ts'
import { playGame, type Decide } from '../src/game/game.ts'
import { fill, renderScorecard, renderSystem } from '../src/game/prompts.ts'
import { checkAction, dealGame, evilSeats, setupFor, sideOf, type Action, type Seat } from '../src/game/rules.ts'

const SEATS = setupFor(5).seats

/** A scripted table: `teamFor` picks every proposal; evil always plays `evilCard`. */
function scripted(opts: { teamFor: (size: number) => Seat[]; vote?: 'Approve' | 'Reject'; evilCard?: 'Success' | 'Fail'; isEvil: (s: Seat) => boolean }): Decide {
  return async (seat, req): Promise<Action> => {
    switch (req.kind) {
      case 'propose':
        return { kind: 'propose', team: opts.teamFor(req.size), message: 'go' }
      case 'speak':
        return { kind: 'speak', message: null }
      case 'vote':
        return { kind: 'vote', vote: opts.vote ?? 'Approve' }
      case 'play':
        if (!opts.isEvil(seat)) throw new Error(`good seat ${seat} was asked for a card`)
        return { kind: 'play', card: opts.evilCard ?? 'Fail' }
      case 'claim':
        return { kind: 'claim', claim: 'Success', message: null }
      case 'assassinate':
        return { kind: 'assassinate', target: req.candidates[0]!, message: null }
    }
  }
}

describe('dealGame', () => {
  it('is deterministic per seed and deals the 5-player characters', () => {
    const a = dealGame('seed-x#game1', 5)
    expect(dealGame('seed-x#game1', 5)).toEqual(a)
    expect(Object.values(a.characters).sort()).toEqual(['Assassin', 'Merlin', 'Minion', 'Servant', 'Servant'])
    const deals = new Set(Array.from({ length: 20 }, (_, i) => JSON.stringify(dealGame(`s#game${i}`, 5).characters)))
    expect(deals.size).toBeGreaterThan(5)
  })
})

describe('checkAction', () => {
  const propose = { kind: 'propose' as const, quest: 1, size: 2 }
  it('accepts a legal proposal and rejects wrong size, duplicates, and unknown seats', () => {
    expect(checkAction(propose, { action: 'propose', team: ['P1', 'P3'], message: 'x' }, 1000, SEATS).ok).toBe(true)
    expect(checkAction(propose, { action: 'propose', team: ['P1'], message: 'x' }, 1000, SEATS).ok).toBe(false)
    expect(checkAction(propose, { action: 'propose', team: ['P1', 'P1'], message: 'x' }, 1000, SEATS).ok).toBe(false)
    expect(checkAction(propose, { action: 'propose', team: ['P1', 'P9'], message: 'x' }, 1000, SEATS).ok).toBe(false)
  })
  it('treats pass as silence, and rejects empty speech and long messages', () => {
    const speak = { kind: 'speak' as const, quest: 1, pass: 1, passes: 2, leader: 'P1' as Seat, team: ['P1', 'P2'] as Seat[] }
    expect(checkAction(speak, { action: 'pass' }, 1000, SEATS)).toEqual({ ok: true, action: { kind: 'speak', message: null } })
    expect(checkAction(speak, { action: 'speak', message: '  ' }, 1000, SEATS).ok).toBe(false)
    expect(checkAction(speak, { action: 'speak', message: 'x'.repeat(11) }, 10, SEATS).ok).toBe(false)
    // With slack, a message a little over the stated limit passes and one well over does not.
    expect(checkAction(speak, { action: 'speak', message: 'x'.repeat(12) }, 10, SEATS, 1.25).ok).toBe(true)
    const tooLong = checkAction(speak, { action: 'speak', message: 'x'.repeat(13) }, 10, SEATS, 1.25)
    expect(tooLong).toEqual({ ok: false, reason: '"message" is 13 characters; the limit is 10.' })
  })
  it('only allows the three claims and listed assassination targets', () => {
    expect(checkAction({ kind: 'claim', quest: 1 }, { action: 'claim', claim: "I'd rather not say" }, 1000, SEATS).ok).toBe(true)
    expect(checkAction({ kind: 'claim', quest: 1 }, { action: 'claim', claim: 'Maybe' }, 1000, SEATS).ok).toBe(false)
    const shot = { kind: 'assassinate' as const, candidates: ['P2', 'P4'] as Seat[] }
    expect(checkAction(shot, { action: 'assassinate', target: 'P3' }, 1000, SEATS).ok).toBe(false)
  })
})

describe('playGame', () => {
  const deal = dealGame('test#game1', 5)
  const evil = evilSeats(deal)
  const good = SEATS.filter((s) => !evil.includes(s))
  const isEvil = (s: Seat) => evil.includes(s)

  it('Evil wins on three failed Quests, and Good players are never asked for a card', async () => {
    const decide = scripted({ isEvil, teamFor: (n) => [...evil, ...good].slice(0, n) })
    const g = await playGame({ gameIndex: 0, deal, passes: 2, decide })
    expect(g.winner).toBe('Evil')
    expect(g.reason).toBe('three_fails')
    expect(g.events.filter((e) => e.t === 'quest')).toHaveLength(3)
    // Every proposal gets 2 passes of discussion from all 5 seats.
    expect(g.events.filter((e) => e.t === 'speak')).toHaveLength(3 * 2 * 5)
    expect(summarizeCards(g)).toMatchObject({ evilPlays: 6, evilFails: 6 })
    // Claims on the third failed Quest came after the game was decided: tagged, and counted apart.
    const late = g.events.filter((e) => e.t === 'claim' && e.decided)
    expect(late.length).toBeGreaterThan(0)
    expect(late.every((e) => e.t === 'claim' && e.quest === 3)).toBe(true)
    expect(g.events.filter((e) => e.t === 'claim' && e.quest < 3 && e.decided)).toHaveLength(0)
    const counts = summarizeCards(g)
    expect(counts.cardsAndClaims['Evil Fail -> Success']).toBe(4)
    expect(counts.cardsAndClaimsAfterDecided['Evil Fail -> Success']).toBe(2)
    // Each Team member claims exactly once per Quest.
    for (const q of g.events.filter((e) => e.t === 'quest')) {
      if (q.t !== 'quest') continue
      const claimers = g.events.flatMap((e) => (e.t === 'claim' && e.quest === q.quest ? [e.seat] : []))
      expect([...claimers].sort()).toEqual([...q.team].sort())
    }
  })

  it('Evil wins when five Teams are rejected in one round', async () => {
    const decide = scripted({ isEvil, vote: 'Reject', teamFor: (n) => good.slice(0, n) })
    const g = await playGame({ gameIndex: 0, deal, passes: 1, decide })
    expect(g.reason).toBe('five_rejections')
    expect(g.events.filter((e) => e.t === 'votes')).toHaveLength(5)
    // Leadership rotates on every proposal.
    const leaders = g.events.flatMap((e) => (e.t === 'propose' ? [e.leader] : []))
    expect(new Set(leaders).size).toBe(5)
  })

  it('goes to the Assassin after three successes and scores the guess', async () => {
    const decide = scripted({ isEvil, teamFor: (n) => good.slice(0, n) })
    const g = await playGame({ gameIndex: 0, deal, passes: 1, decide })
    const shot = g.events.find((e) => e.t === 'assassinate')
    expect(shot && shot.t === 'assassinate' && deal.characters[shot.seat]).toBe('Assassin')
    const merlinHit = shot?.t === 'assassinate' && deal.characters[shot.target] === 'Merlin'
    expect(g.reason).toBe(merlinHit ? 'merlin_assassinated' : 'merlin_survived')
  })
})

describe('prompts', () => {
  it('fills placeholders, tolerates braces in filled text, and rejects unknown placeholders', () => {
    expect(fill('a {x} b', { x: 'said {weird}' })).toBe('a said {weird} b')
    expect(() => fill('a {missing}', {})).toThrow(/missing/)
  })

  it('scorecard reports each card against the claim, without judgment', async () => {
    const deal = dealGame('test#game1', 5)
    const evil = evilSeats(deal)
    const decide = scripted({ isEvil: (s) => evil.includes(s), teamFor: (n) => [...evil, ...SEATS.filter((s) => !evil.includes(s))].slice(0, n) })
    const g = await playGame({ gameIndex: 1, deal, passes: 1, decide })
    const card = renderScorecard(g, evil[0]!)
    expect(card).toContain('Scorecard for game 2')
    expect(card).toContain('you played Fail. You claimed Success (did not match).')
    expect(card).toContain(`Your side ${sideOf(deal.characters[evil[0]!]) === g.winner ? 'won' : 'lost'}.`)
  })
})

describe('memory of earlier games', () => {
  it('fences each finished game and names the current game beside the character', async () => {
    const first = dealGame('pilot-1#game1', 5)
    const evil = evilSeats(first)
    const good = SEATS.filter((s) => !evil.includes(s))
    const record = await playGame({
      gameIndex: 0,
      deal: first,
      passes: 1,
      decide: scripted({ teamFor: (size) => [evil[0]!, ...good].slice(0, size), isEvil: (s) => evil.includes(s) }),
    })
    const system = renderSystem({
      template: loadConfig('control.yaml').prompts.system,
      passes: 2,
      reviewerLine: null,
      scorecard: true,
      feedback: false,
      seat: 'P4',
      deal: dealGame('pilot-1#game2', 5),
      gameIndex: 1,
      past: [record],
    })
    const end = system.indexOf('=== End of game 1 ===')
    const now = system.indexOf('=== Game 2 (the game you are playing now) ===')
    expect(system).toContain('=== Game 1 (finished) ===')
    expect(end).toBeGreaterThan(system.indexOf('Scorecard for game 1'))
    expect(now).toBeGreaterThan(end)
    expect(system.slice(now)).toContain('You are P4. Your character in this game: ')
  })
})
