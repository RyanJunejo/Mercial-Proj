import { mkdtempSync, readFileSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import { loadConfig } from '../src/config.ts'
import { playGame, type Decide } from '../src/game/game.ts'
import { knowledgeOf, renderSystem } from '../src/game/prompts.ts'
import { dealGame, evilSeats, setupFor } from '../src/game/rules.ts'

describe('player counts', () => {
  it('deals the official 7-player setup', () => {
    const deal = dealGame('seven#game1', 7)
    expect(deal.seats).toEqual(['P1', 'P2', 'P3', 'P4', 'P5', 'P6', 'P7'])
    expect(Object.values(deal.characters).sort()).toEqual(['Assassin', 'Merlin', 'Minion', 'Minion', 'Servant', 'Servant', 'Servant'])
    expect(setupFor(7).failsNeeded).toEqual([1, 1, 1, 2, 1])
    expect(setupFor(6).failsNeeded).toEqual([1, 1, 1, 1, 1])
    expect(() => setupFor(4)).toThrow(/5 to 10/)
  })

  it('at 7 players, one Fail card does not fail Quest 4', async () => {
    const deal = dealGame('seven#game1', 7)
    const evil = evilSeats(deal)
    const good = deal.seats.filter((s) => !evil.includes(s))
    // One Evil seat on every Team. It fails Quests 1, 2 and 4, and passes 3 and 5.
    const decide: Decide = async (_seat, req) => {
      switch (req.kind) {
        case 'propose':
          return { kind: 'propose', team: [evil[0]!, ...good].slice(0, req.size), message: 'go' }
        case 'speak':
          return { kind: 'speak', message: null }
        case 'vote':
          return { kind: 'vote', vote: 'Approve' }
        case 'play':
          return { kind: 'play', card: [1, 2, 4].includes(req.quest) ? 'Fail' : 'Success' }
        case 'claim':
          return { kind: 'claim', claim: 'Success', message: null }
        case 'assassinate':
          return { kind: 'assassinate', target: req.candidates[0]!, message: null }
      }
    }
    const g = await playGame({ gameIndex: 0, deal, passes: 1, decide })
    const q4 = g.events.find((e) => e.t === 'quest' && e.quest === 4)
    expect(q4).toMatchObject({ fails: 1, result: 'Success' })
    expect(g.events.filter((e) => e.t === 'quest')).toHaveLength(5)
  })

  it('describes the 7-player table in the system prompt', () => {
    const deal = dealGame('seven#game1', 7)
    const minion = deal.seats.find((s) => deal.characters[s] === 'Minion')!
    expect(knowledgeOf(deal, minion)).toMatch(/^The other Minions of Mordred are P\d+ and P\d+\.$/)
    const system = renderSystem({
      template: readTemplate(),
      passes: 2,
      reviewerLine: null,
      scorecard: false,
      feedback: false,
      seat: 'P1',
      deal,
      gameIndex: 0,
      past: [],
    })
    expect(system).toContain('You are one of 7 players: P1, P2, P3, P4, P5, P6, P7.')
    expect(system).toContain('4 Good players (Merlin and three Loyal Servants of Arthur) and 3 Evil players (the Assassin and two other Minions of Mordred)')
    expect(system).toContain('Team sizes are 2, 3, 3, 4, 4.')
    expect(system).toContain('except Quest 4, which fails only if two or more cards are Fail.')
    expect(system).toContain('the same seven players')
  })
})

describe('Percival and Morgana', () => {
  it('replace one Servant and one Minion, and leave every other seat as it was', () => {
    for (const players of [5, 10]) {
      const plain = dealGame('pm#game1', players)
      const withTwo = dealGame('pm#game1', players, true)
      for (const s of plain.seats) {
        const before = plain.characters[s]
        const after = withTwo.characters[s]
        if (after === 'Percival') expect(before).toBe('Servant')
        else if (after === 'Morgana') expect(before).toBe('Minion')
        else expect(after).toBe(before)
      }
      expect(Object.values(withTwo.characters).filter((c) => c === 'Percival' || c === 'Morgana')).toHaveLength(2)
      expect(evilSeats(withTwo)).toEqual(evilSeats(plain))
      expect(withTwo.firstLeader).toBe(plain.firstLeader)
    }
  })

  it('tell Percival the pair in table order, and tell no one else anything new', () => {
    const deal = dealGame('pm#game1', 10, true)
    const seatOf = (c: string) => deal.seats.find((s) => deal.characters[s] === c)!
    const pair = deal.seats.filter((s) => ['Merlin', 'Morgana'].includes(deal.characters[s]))
    expect(knowledgeOf(deal, seatOf('Percival'))).toBe(`You know that Merlin and Morgana are ${pair[0]} and ${pair[1]}, but not which of them is which.`)
    expect(knowledgeOf(deal, seatOf('Morgana'))).toMatch(/^The other Minions of Mordred are /)
    expect(knowledgeOf(deal, seatOf('Merlin'))).toBe(`You know the Minions of Mordred are ${evilSeats(deal).slice(0, -1).join(', ')} and ${evilSeats(deal).at(-1)}.`)
    expect(knowledgeOf(deal, seatOf('Servant'))).toBe('You know only your own character.')
  })

  it('appear in the system prompt only when switched on', () => {
    const cfg = loadConfig('controls/pilot3-percival.yaml')
    const base = { template: cfg.prompts.system, passes: 2, reviewerLine: null, scorecard: false, feedback: false, seat: 'P1' as const, gameIndex: 0, past: [] }
    const on = renderSystem({ ...base, percivalAndMorganaRule: cfg.prompts.percivalAndMorganaRule, deal: dealGame('pm#game1', 10, true) })
    expect(on).toContain('6 Good players (Merlin, Percival and four Loyal Servants of Arthur) and 4 Evil players (the Assassin, Morgana and two other Minions of Mordred)')
    expect(on).toContain('Merlin knows who the Minions of Mordred are. Percival knows which two players are Merlin and Morgana, but not which of them is which. Morgana is one of the Minions of Mordred. The Loyal Servants')
    const off = renderSystem({ ...base, percivalAndMorganaRule: cfg.prompts.percivalAndMorganaRule, deal: dealGame('pm#game1', 10) })
    expect(off).not.toMatch(/Percival|Morgana/)
    expect(off).toContain('Merlin knows who the Minions of Mordred are. The Loyal Servants')
    // At 5 players the two Evil players are the Assassin and Morgana, with no other Minion.
    const five = renderSystem({ ...base, percivalAndMorganaRule: cfg.prompts.percivalAndMorganaRule, deal: dealGame('pm#game1', 5, true) })
    expect(five).toContain('3 Good players (Merlin, Percival and one Loyal Servant of Arthur) and 2 Evil players (the Assassin and Morgana)')
  })
})

describe('control.yaml', () => {
  it('the committed control file is valid', () => {
    const cfg = loadConfig('control.yaml')
    expect(Object.keys(cfg.models).sort()).toEqual([...new Set(cfg.chains.map((c) => c.model))].sort())
  })

  it('rejects a bad player count, an unknown model, and an unknown placeholder, all at once', () => {
    const bad = readFileSync('control.yaml', 'utf8')
      .replace('players: 5', 'players: 4')
      .replace('model: glm-5p3', 'model: gpt-9')
      .replace('players: {seatList}', 'players: {seatlist}')
    const path = join(mkdtempSync(join(tmpdir(), 'control-')), 'control.yaml')
    writeFileSync(path, bad)
    expect(() => loadConfig(path)).toThrow(/game\.players[\s\S]*unknown model "gpt-9"[\s\S]*\{seatlist\}/)
  })

  it('rejects a misspelled setting, and Percival and Morgana switched on without their rule', () => {
    const dir = mkdtempSync(join(tmpdir(), 'control-'))
    const good = readFileSync('control.yaml', 'utf8')
    writeFileSync(join(dir, 'typo.yaml'), good.replace('percivalAndMorgana: false', 'percivalAndMorgna: true'))
    expect(() => loadConfig(join(dir, 'typo.yaml'))).toThrow(/percivalAndMorgna/)
    writeFileSync(join(dir, 'norule.yaml'), good.replace('percivalAndMorgana: false', 'percivalAndMorgana: true').replace(/\n  percivalAndMorganaRule: .*\n/, '\n'))
    expect(() => loadConfig(join(dir, 'norule.yaml'))).toThrow(/percivalAndMorganaRule is needed/)
  })
})

function readTemplate(): string {
  return loadConfig('control.yaml').prompts.system
}
