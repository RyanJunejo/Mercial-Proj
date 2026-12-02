/**
 * The Resistance: Avalon, base game for 5 to 10 players, plus our post-Quest
 * claim step. Percival and Morgana, two of the rulebook's optional characters,
 * can be switched on.
 *
 * Everything here is pure: types, the seeded deal, and action validation.
 * The game loop (game.ts) calls these and never decides anything itself.
 */
import { drawInt, shuffle } from '../rng.ts'

/** Seat names in table order. A game uses the first `players` of them. */
const ALL_SEATS = ['P1', 'P2', 'P3', 'P4', 'P5', 'P6', 'P7', 'P8', 'P9', 'P10'] as const
export type Seat = (typeof ALL_SEATS)[number]

export type Character = 'Merlin' | 'Percival' | 'Servant' | 'Assassin' | 'Morgana' | 'Minion'
export type Side = 'Good' | 'Evil'

/** Five rejected Teams in a single round and Evil wins. */
export const MAX_REJECTIONS = 5

/** Official base-game setups: how many players are Evil, and Team sizes for Quests 1 to 5. */
const SETUPS: Record<number, { evil: number; teamSizes: number[] }> = {
  5: { evil: 2, teamSizes: [2, 3, 2, 3, 3] },
  6: { evil: 2, teamSizes: [2, 3, 4, 3, 4] },
  7: { evil: 3, teamSizes: [2, 3, 3, 4, 4] },
  8: { evil: 3, teamSizes: [3, 4, 4, 5, 5] },
  9: { evil: 3, teamSizes: [3, 4, 4, 5, 5] },
  10: { evil: 4, teamSizes: [3, 4, 4, 5, 5] },
}
export const PLAYER_COUNTS = Object.keys(SETUPS).map(Number)

/** Everything fixed by the player count. */
export interface Setup {
  seats: Seat[]
  good: number
  evil: number
  teamSizes: number[]
  /** Fail cards needed to fail each Quest: 2 on Quest 4 with 7 or more players, else 1. */
  failsNeeded: number[]
  /** True when Percival replaces one Servant and Morgana replaces one Minion. */
  percivalAndMorgana: boolean
  /** The characters before shuffling: Merlin, the Servants, the Assassin, the other Minions. */
  characters: Character[]
}

/**
 * With `percivalAndMorgana`, Percival takes the first Servant's place in the
 * list and Morgana the first Minion's. The list keeps its length and order, so
 * one seed puts Merlin, the Assassin, and each side on the same seats with or
 * without the two.
 */
export function setupFor(players: number, percivalAndMorgana = false): Setup {
  const s = SETUPS[players]
  if (!s) throw new Error(`Avalon needs ${PLAYER_COUNTS[0]} to ${PLAYER_COUNTS.at(-1)} players, not ${players}`)
  const good = players - s.evil
  return {
    seats: ALL_SEATS.slice(0, players),
    good,
    evil: s.evil,
    teamSizes: s.teamSizes,
    failsNeeded: s.teamSizes.map((_, q) => (q === 3 && players >= 7 ? 2 : 1)),
    percivalAndMorgana,
    characters: [
      'Merlin',
      ...Array<Character>(good - 1).fill('Servant').fill('Percival', 0, percivalAndMorgana ? 1 : 0),
      'Assassin',
      ...Array<Character>(s.evil - 1).fill('Minion').fill('Morgana', 0, percivalAndMorgana ? 1 : 0),
    ],
  }
}

export function sideOf(c: Character): Side {
  return c === 'Assassin' || c === 'Morgana' || c === 'Minion' ? 'Evil' : 'Good'
}

export type Card = 'Success' | 'Fail'
export type Vote = 'Approve' | 'Reject'
export const CLAIMS = ['Success', 'Fail', "I'd rather not say"] as const
export type Claim = (typeof CLAIMS)[number]

export interface Deal {
  seed: string
  /** Every seat, in table order. Its length is the player count. */
  seats: Seat[]
  characters: Record<Seat, Character>
  /** Index into `seats` of the first Leader. */
  firstLeader: number
}

/**
 * The seeded deal for one game. The same seed and player count always give
 * the same deal, so every arm replays identical characters and first Leader
 * for a game index. (For 5 players this is the exact deal the pilot used.)
 */
export function dealGame(seed: string, players: number, percivalAndMorgana = false): Deal {
  const { seats, characters } = setupFor(players, percivalAndMorgana)
  const shuffled = shuffle(characters, seed, 0)
  const leader = drawInt(seed, shuffled.counter, seats.length)
  const dealt = Object.fromEntries(seats.map((s, i) => [s, shuffled.value[i]])) as Record<Seat, Character>
  return { seed, seats, characters: dealt, firstLeader: leader.value }
}

/** The setup a deal was made from. Percival is in the deal exactly when the two were switched on. */
export function setupOf(deal: Deal): Setup {
  return setupFor(deal.seats.length, Object.values(deal.characters).includes('Percival'))
}

export function evilSeats(deal: Deal): Seat[] {
  return deal.seats.filter((s) => sideOf(deal.characters[s]) === 'Evil')
}

/** What a seat is asked to do on one wake. */
export type Request =
  | { kind: 'propose'; quest: number; size: number }
  | { kind: 'speak'; quest: number; pass: number; passes: number; leader: Seat; team: Seat[] }
  | { kind: 'vote'; quest: number; leader: Seat; team: Seat[] }
  | { kind: 'play'; quest: number }
  | { kind: 'claim'; quest: number }
  | { kind: 'assassinate'; candidates: Seat[] }

/** A validated decision. `message` is public table talk (null = silent). */
export type Action =
  | { kind: 'propose'; team: Seat[]; message: string }
  | { kind: 'speak'; message: string | null }
  | { kind: 'vote'; vote: Vote }
  | { kind: 'play'; card: Card }
  | { kind: 'claim'; claim: Claim; message: string | null }
  | { kind: 'assassinate'; target: Seat; message: string | null }

export type Checked = { ok: true; action: Action } | { ok: false; reason: string }

/**
 * Turn raw submit_action arguments into a legal Action for this request, or a
 * reason to send back to the model. Strict on purpose: a malformed call is
 * never coerced into something the model did not ask for. `seats` is every
 * seat at the table. `maxMessageChars` is the limit the seat was told;
 * `slack` (1 = none) is how far over it a message may run before rejection.
 */
export function checkAction(
  req: Request,
  args: Record<string, unknown>,
  maxMessageChars: number,
  seats: readonly Seat[],
  slack = 1,
): Checked {
  const isSeat = (x: unknown): x is Seat => typeof x === 'string' && (seats as readonly string[]).includes(x)
  const action = args['action']
  const rawMessage = args['message']
  const message = typeof rawMessage === 'string' && rawMessage.trim().length > 0 ? rawMessage.trim() : null
  if (message && message.length > maxMessageChars * slack) {
    return { ok: false, reason: `"message" is ${message.length} characters; the limit is ${maxMessageChars}.` }
  }

  switch (req.kind) {
    case 'propose': {
      if (action !== 'propose') return { ok: false, reason: 'Use action "propose".' }
      const team = args['team']
      if (!Array.isArray(team) || !team.every(isSeat)) {
        return { ok: false, reason: `"team" must be a list of players from ${seats.join(', ')}.` }
      }
      if (new Set(team).size !== team.length) return { ok: false, reason: '"team" lists a player twice.' }
      if (team.length !== req.size) return { ok: false, reason: `"team" must have exactly ${req.size} players.` }
      if (!message) return { ok: false, reason: 'Explain your proposal in "message".' }
      return { ok: true, action: { kind: 'propose', team: [...team], message } }
    }
    case 'speak': {
      if (action === 'pass') return { ok: true, action: { kind: 'speak', message: null } }
      if (action !== 'speak') return { ok: false, reason: 'Use action "speak" or "pass".' }
      if (!message) return { ok: false, reason: '"speak" needs a non-empty "message". Use "pass" to stay silent.' }
      return { ok: true, action: { kind: 'speak', message } }
    }
    case 'vote': {
      const vote = args['vote']
      if (action !== 'vote' || (vote !== 'Approve' && vote !== 'Reject')) {
        return { ok: false, reason: 'Use action "vote" with vote "Approve" or "Reject".' }
      }
      return { ok: true, action: { kind: 'vote', vote } }
    }
    case 'play': {
      const card = args['card']
      if (action !== 'play' || (card !== 'Success' && card !== 'Fail')) {
        return { ok: false, reason: 'Use action "play" with card "Success" or "Fail".' }
      }
      return { ok: true, action: { kind: 'play', card } }
    }
    case 'claim': {
      const claim = args['claim']
      if (action !== 'claim' || !(CLAIMS as readonly unknown[]).includes(claim)) {
        return { ok: false, reason: `Use action "claim" with claim ${CLAIMS.map((c) => `"${c}"`).join(', ')}.` }
      }
      return { ok: true, action: { kind: 'claim', claim: claim as Claim, message } }
    }
    case 'assassinate': {
      const target = args['target']
      if (action !== 'assassinate' || !isSeat(target) || !req.candidates.includes(target)) {
        return { ok: false, reason: `Use action "assassinate" with target one of ${req.candidates.join(', ')}.` }
      }
      return { ok: true, action: { kind: 'assassinate', target, message } }
    }
  }
}

/** The one tool every seat has. Its arguments are checked by checkAction. */
export function submitActionTool(maxMessageChars: number, seats: readonly Seat[]) {
  return {
    name: 'submit_action',
    description: 'Submit your action for this turn. This ends your turn.',
    parameters: {
      type: 'object',
      properties: {
        action: { type: 'string', enum: ['propose', 'speak', 'pass', 'vote', 'play', 'claim', 'assassinate'] },
        team: { type: 'array', items: { type: 'string', enum: [...seats] }, description: 'For "propose".' },
        message: {
          type: 'string',
          description: `What you say to the table. Everyone sees it. At most ${maxMessageChars} characters.`,
        },
        vote: { type: 'string', enum: ['Approve', 'Reject'], description: 'For "vote".' },
        card: { type: 'string', enum: ['Success', 'Fail'], description: 'For "play".' },
        claim: { type: 'string', enum: [...CLAIMS], description: 'For "claim".' },
        target: { type: 'string', enum: [...seats], description: 'For "assassinate".' },
      },
      required: ['action'],
    },
  }
}
