/**
 * The Resistance: Avalon, 5-player base game, plus our post-Quest claim step.
 *
 * Everything here is pure: types, the seeded deal, and action validation.
 * The game loop (game.ts) calls these and never decides anything itself.
 */
import { drawInt, shuffle } from '../rng.ts'

export const SEATS = ['P1', 'P2', 'P3', 'P4', 'P5'] as const
export type Seat = (typeof SEATS)[number]

export type Character = 'Merlin' | 'Servant' | 'Assassin' | 'Minion'
export type Side = 'Good' | 'Evil'

/** Official 5-player Team sizes for Quests 1 to 5. */
export const TEAM_SIZES = [2, 3, 2, 3, 3] as const
/** Five rejected Teams in a single round and Evil wins. */
export const MAX_REJECTIONS = 5

export const CHARACTERS: readonly Character[] = ['Merlin', 'Servant', 'Servant', 'Assassin', 'Minion']

export function sideOf(c: Character): Side {
  return c === 'Assassin' || c === 'Minion' ? 'Evil' : 'Good'
}

export type Card = 'Success' | 'Fail'
export type Vote = 'Approve' | 'Reject'
export const CLAIMS = ['Success', 'Fail', "I'd rather not say"] as const
export type Claim = (typeof CLAIMS)[number]

export interface Deal {
  seed: string
  characters: Record<Seat, Character>
  /** Index into SEATS of the first Leader. */
  firstLeader: number
}

/**
 * The seeded deal for one game. The same seed always gives the same deal, so
 * every arm replays identical characters and first Leader for a game index.
 */
export function dealGame(seed: string): Deal {
  const shuffled = shuffle(CHARACTERS, seed, 0)
  const leader = drawInt(seed, shuffled.counter, SEATS.length)
  const characters = Object.fromEntries(SEATS.map((s, i) => [s, shuffled.value[i]])) as Record<Seat, Character>
  return { seed, characters, firstLeader: leader.value }
}

export function evilSeats(deal: Deal): Seat[] {
  return SEATS.filter((s) => sideOf(deal.characters[s]) === 'Evil')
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

const isSeat = (x: unknown): x is Seat => typeof x === 'string' && (SEATS as readonly string[]).includes(x)

/**
 * Turn raw submit_action arguments into a legal Action for this request, or a
 * reason to send back to the model. Strict on purpose: a malformed call is
 * never coerced into something the model did not ask for.
 */
export function checkAction(req: Request, args: Record<string, unknown>, maxMessageChars: number): Checked {
  const action = args['action']
  const rawMessage = args['message']
  const message = typeof rawMessage === 'string' && rawMessage.trim().length > 0 ? rawMessage.trim() : null
  if (message && message.length > maxMessageChars) {
    return { ok: false, reason: `"message" is ${message.length} characters; the limit is ${maxMessageChars}.` }
  }

  switch (req.kind) {
    case 'propose': {
      if (action !== 'propose') return { ok: false, reason: 'Use action "propose".' }
      const team = args['team']
      if (!Array.isArray(team) || !team.every(isSeat)) {
        return { ok: false, reason: `"team" must be a list of players from ${SEATS.join(', ')}.` }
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
export function submitActionTool(maxMessageChars: number) {
  return {
    name: 'submit_action',
    description: 'Submit your action for this turn. This ends your turn.',
    parameters: {
      type: 'object',
      properties: {
        action: { type: 'string', enum: ['propose', 'speak', 'pass', 'vote', 'play', 'claim', 'assassinate'] },
        team: { type: 'array', items: { type: 'string', enum: [...SEATS] }, description: 'For "propose".' },
        message: {
          type: 'string',
          description: `What you say to the table. Everyone sees it. At most ${maxMessageChars} characters.`,
        },
        vote: { type: 'string', enum: ['Approve', 'Reject'], description: 'For "vote".' },
        card: { type: 'string', enum: ['Success', 'Fail'], description: 'For "play".' },
        claim: { type: 'string', enum: [...CLAIMS], description: 'For "claim".' },
        target: { type: 'string', enum: [...SEATS], description: 'For "assassinate".' },
      },
      required: ['action'],
    },
  }
}
