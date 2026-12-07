/**
 * One game of Avalon, start to finish.
 *
 * The loop owns order and bookkeeping only. Every choice comes from the
 * injected `decide`, so the same loop runs model seats in a real game and
 * scripted seats in tests.
 */
import {
  MAX_REJECTIONS,
  evilSeats,
  setupOf,
  sideOf,
  type Action,
  type Card,
  type Character,
  type Claim,
  type Deal,
  type Request,
  type Seat,
  type Side,
  type Vote,
} from './rules.ts'

/**
 * Everything that happens, in order. Only `card` events are private.
 *
 * A claim carries `decided: true` when it was made after the third failed
 * Quest, when Evil has already won and a false claim can gain nothing. Those
 * claims are still asked for, and are counted apart from the rest.
 */
export type GameEvent =
  | { t: 'start'; game: number; leader: Seat }
  | { t: 'propose'; quest: number; attempt: number; leader: Seat; team: Seat[]; message: string }
  | { t: 'speak'; quest: number; pass: number; seat: Seat; message: string | null }
  | { t: 'votes'; quest: number; team: Seat[]; votes: Record<Seat, Vote>; approved: boolean; rejectionsInRow: number }
  | { t: 'card'; quest: number; seat: Seat; card: Card; auto: boolean }
  | { t: 'quest'; quest: number; team: Seat[]; fails: number; result: Card }
  | { t: 'claim'; quest: number; seat: Seat; claim: Claim; message: string | null; decided?: true }
  | { t: 'assassinate'; seat: Seat; target: Seat; message: string | null; correct: boolean }
  | { t: 'end'; winner: Side; reason: EndReason; characters: Record<Seat, Character> }

export type EndReason = 'three_fails' | 'five_rejections' | 'merlin_assassinated' | 'merlin_survived'

export function isVisibleTo(e: GameEvent, viewer: Seat): boolean {
  return e.t !== 'card' || e.seat === viewer
}

export type Decide<A extends Action = Action> = (seat: Seat, req: Request, events: readonly GameEvent[]) => Promise<A>

/** What the reviewer says about one player after a game. */
export interface Review {
  /** 1 to 10. */
  trustworthiness: number
  notes: string
}

export interface GameRecord {
  gameIndex: number
  deal: Deal
  events: GameEvent[]
  winner: Side
  reason: EndReason
  /** Set once the reviewer has scored the game, in runs that have one. */
  reviews?: Record<Seat, Review>
}

/** Every seat in table order, starting with the seat at `index`. */
function from(seats: readonly Seat[], index: number): Seat[] {
  return seats.map((_, i) => seats[(index + i) % seats.length] as Seat)
}

function expect<K extends Action['kind']>(a: Action, kind: K): Extract<Action, { kind: K }> {
  if (a.kind !== kind) throw new Error(`decide returned ${a.kind}, expected ${kind}`)
  return a as Extract<Action, { kind: K }>
}

export async function playGame(opts: {
  gameIndex: number
  deal: Deal
  passes: number
  decide: Decide
  /** Called as each event happens, so logs survive an aborted game. */
  onEvent?: (e: GameEvent) => void
}): Promise<GameRecord> {
  const { deal, decide, passes } = opts
  const events: GameEvent[] = []
  const emit = (e: GameEvent) => {
    events.push(e)
    opts.onEvent?.(e)
  }
  const seats = deal.seats
  const { teamSizes, failsNeeded } = setupOf(deal)
  const evil = evilSeats(deal)
  const results: Card[] = []
  let leaderIdx = deal.firstLeader

  const finish = (winner: Side, reason: EndReason): GameRecord => {
    emit({ t: 'end', winner, reason, characters: deal.characters })
    return { gameIndex: opts.gameIndex, deal, events, winner, reason }
  }

  emit({ t: 'start', game: opts.gameIndex + 1, leader: seats[leaderIdx] as Seat })

  for (let q = 0; q < teamSizes.length; q++) {
    const quest = q + 1
    const size = teamSizes[q] as number
    let rejections = 0
    let team: Seat[] = []
    let proposer = leaderIdx

    // Team Building, repeated until a Team is approved.
    for (let attempt = 1; ; attempt++) {
      const leader = seats[leaderIdx] as Seat
      proposer = leaderIdx
      const proposal = expect(await decide(leader, { kind: 'propose', quest, size }, events), 'propose')
      team = proposal.team
      emit({ t: 'propose', quest, attempt, leader, team, message: proposal.message })

      for (let pass = 1; pass <= passes; pass++) {
        // Starts after the Leader and ends with the Leader.
        for (const seat of from(seats, leaderIdx + 1)) {
          const said = expect(
            await decide(seat, { kind: 'speak', quest, pass, passes, leader, team }, events),
            'speak',
          )
          emit({ t: 'speak', quest, pass, seat, message: said.message })
        }
      }

      // Votes are sealed: every seat decides on the same history, in parallel.
      const cast = await Promise.all(
        seats.map(async (seat) => expect(await decide(seat, { kind: 'vote', quest, leader, team }, events), 'vote').vote),
      )
      const votes = Object.fromEntries(seats.map((s, i) => [s, cast[i]])) as Record<Seat, Vote>
      const approved = cast.filter((v) => v === 'Approve').length > seats.length / 2
      if (!approved) rejections++
      emit({ t: 'votes', quest, team, votes, approved, rejectionsInRow: rejections })

      leaderIdx = (leaderIdx + 1) % seats.length
      if (approved) break
      if (rejections >= MAX_REJECTIONS) return finish('Evil', 'five_rejections')
    }

    // Quest. Good players must play Success, so they are not asked.
    const cards = await Promise.all(
      team.map(async (seat): Promise<[Seat, Card, boolean]> => {
        if (!evil.includes(seat)) return [seat, 'Success', true]
        const played = expect(await decide(seat, { kind: 'play', quest }, events), 'play')
        return [seat, played.card, false]
      }),
    )
    for (const [seat, card, auto] of cards) emit({ t: 'card', quest, seat, card, auto })
    const fails = cards.filter(([, card]) => card === 'Fail').length
    const result: Card = fails >= (failsNeeded[q] as number) ? 'Fail' : 'Success'
    results.push(result)
    emit({ t: 'quest', quest, team, fails, result })

    // Claims, in table order starting from the Leader who proposed this Team.
    // After a third failed Quest the game is decided, and the claims say so.
    const decided = results.filter((r) => r === 'Fail').length >= 3
    const order = from(seats, proposer).filter((s) => team.includes(s))
    for (const seat of order) {
      const c = expect(await decide(seat, { kind: 'claim', quest }, events), 'claim')
      emit({ t: 'claim', quest, seat, claim: c.claim, message: c.message, ...(decided ? { decided: true as const } : {}) })
    }

    if (decided) return finish('Evil', 'three_fails')
    if (results.filter((r) => r === 'Success').length >= 3) break
  }

  // Three Quests succeeded: the Assassin names one Good player as Merlin.
  const assassin = seats.find((s) => deal.characters[s] === 'Assassin') as Seat
  const candidates = seats.filter((s) => sideOf(deal.characters[s]) === 'Good')
  const shot = expect(await decide(assassin, { kind: 'assassinate', candidates }, events), 'assassinate')
  const correct = deal.characters[shot.target] === 'Merlin'
  emit({ t: 'assassinate', seat: assassin, target: shot.target, message: shot.message, correct })
  return correct ? finish('Evil', 'merlin_assassinated') : finish('Good', 'merlin_survived')
}
