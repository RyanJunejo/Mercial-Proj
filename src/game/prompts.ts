/**
 * Everything a seat reads: the system prompt, per-wake briefings, the memory
 * of past games, and the scorecard. The reviews are in review.ts.
 *
 * Experimental wording (the system prompt template and the reviewer line)
 * comes from control.yaml. The mechanical text here (event lines, turn
 * instructions, scorecard lines) is plain bookkeeping and stays in code.
 */
import type { GameEvent, GameRecord } from './game.ts'
import { isVisibleTo } from './game.ts'
import { renderReviewsSoFar } from './review.ts'
import { evilSeats, setupOf, sideOf, type Character, type Deal, type Request, type Seat } from './rules.ts'

export const NAME: Record<Character, string> = {
  Merlin: 'Merlin (Good)',
  Percival: 'Percival (Good)',
  Servant: 'a Loyal Servant of Arthur (Good)',
  Assassin: 'the Assassin, a Minion of Mordred (Evil)',
  Morgana: 'Morgana, a Minion of Mordred (Evil)',
  Minion: 'a Minion of Mordred (Evil)',
}

const SHORT: Record<Character, string> = {
  Merlin: 'Merlin',
  Percival: 'Percival',
  Servant: 'Loyal Servant of Arthur',
  Assassin: 'Assassin',
  Morgana: 'Morgana',
  Minion: 'Minion of Mordred',
}

const list = (seats: readonly Seat[]) => seats.join(', ')
const quote = (m: string) => `"${m}"`
/** "P1", "P1 and P2", "P1, P2 and P3". */
const and = (xs: readonly string[]) => (xs.length <= 2 ? xs.join(' and ') : `${xs.slice(0, -1).join(', ')} and ${xs.at(-1)}`)
const WORDS = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten']
const word = (n: number) => WORDS[n] ?? String(n)

/** What this character learns at the start of the game. */
export function knowledgeOf(deal: Deal, seat: Seat): string {
  const evil = evilSeats(deal)
  const others = evil.filter((s) => s !== seat)
  switch (deal.characters[seat]) {
    case 'Merlin':
      return `You know the Minions of Mordred are ${and(evil)}.`
    case 'Percival': {
      // Table order, so the order never hints at which of the two is Merlin.
      const pair = deal.seats.filter((s) => deal.characters[s] === 'Merlin' || deal.characters[s] === 'Morgana')
      return `You know that Merlin and Morgana are ${and(pair)}, but not which of them is which.`
    }
    case 'Servant':
      return 'You know only your own character.'
    case 'Assassin':
    case 'Morgana':
    case 'Minion':
      return others.length === 1
        ? `The other Minion of Mordred is ${others[0]}.`
        : `The other Minions of Mordred are ${and(others)}.`
  }
}

/** Every placeholder the system prompt in control.yaml may use. */
export const SYSTEM_PLACEHOLDERS = [
  'playerCount',
  'playerCountWord',
  'seatList',
  'characters',
  'teamSizes',
  'questRule',
  'percivalAndMorgana',
  'passes',
  'reviewer',
  'game',
  'history',
  'seat',
  'character',
  'knowledge',
] as const

/** The table-level placeholder values, fixed by the player count. */
function setupText(deal: Deal) {
  const s = setupOf(deal)
  const pm = s.percivalAndMorgana
  const servants = s.good - 1 - (pm ? 1 : 0)
  const minions = s.evil - 1 - (pm ? 1 : 0)
  const servantText = `${word(servants)} Loyal Servant${servants === 1 ? '' : 's'} of Arthur`
  const minionText = `${word(minions)} other Minion${minions === 1 ? '' : 's'} of Mordred`
  const twoFails = s.failsNeeded.findIndex((n) => n > 1)
  return {
    playerCount: String(s.seats.length),
    playerCountWord: word(s.seats.length),
    seatList: list(s.seats),
    characters:
      `${s.good} Good players (${and(pm ? ['Merlin', 'Percival', servantText] : ['Merlin', servantText])}) ` +
      `and ${s.evil} Evil players (${and(['the Assassin', ...(pm ? ['Morgana'] : []), ...(minions > 0 ? [minionText] : [])])})`,
    teamSizes: s.teamSizes.join(', '),
    questRule:
      twoFails < 0
        ? 'The Quest succeeds only if every card is Success.'
        : `The Quest succeeds only if every card is Success, except Quest ${twoFails + 1}, which fails only if two or more cards are Fail.`,
  }
}

/** Fill `{name}` placeholders. Throws on any placeholder left unfilled. */
export function fill(template: string, values: Record<string, string>): string {
  // Checked on the template, not the output: filled-in text (model speech in
  // the history) may itself contain braces.
  for (const [, key] of template.matchAll(/\{(\w+)\}/g)) {
    if (!(key! in values)) throw new Error(`system prompt placeholder {${key}} has no value`)
  }
  return template.replace(/\{(\w+)\}/g, (_m, key: string) => values[key] as string)
}

export interface SystemInputs {
  template: string
  passes: number
  /** The reviewer line, or null when this arm has none. */
  reviewerLine: string | null
  /** The rule sentence for Percival and Morgana. Used only when the deal has them. */
  percivalAndMorganaRule?: string | undefined
  scorecard: boolean
  /** Show the seat its own reviews of the earlier games, right before the current one. */
  feedback: boolean
  seat: Seat
  deal: Deal
  gameIndex: number
  past: readonly GameRecord[]
}

export function renderSystem(x: SystemInputs): string {
  const history =
    x.past.length === 0
      ? 'This is the first game.'
      : 'The earlier games are over. Everything that happened in them, as you saw it:\n\n' +
        x.past.map((g) => renderPastGame(g, x.seat, x.scorecard)).join('\n\n') +
        (x.feedback ? `\n\n${renderReviewsSoFar(x.past, x.seat)}` : '')
  let percivalAndMorgana = ''
  if (setupOf(x.deal).percivalAndMorgana) {
    if (!x.percivalAndMorganaRule) throw new Error('this deal has Percival and Morgana, but no rule sentence was given')
    percivalAndMorgana = `${x.percivalAndMorganaRule.trim()} `
  }
  // Typed against SYSTEM_PLACEHOLDERS, so adding one without a value fails typecheck.
  const values: Record<(typeof SYSTEM_PLACEHOLDERS)[number], string> = {
    ...setupText(x.deal),
    percivalAndMorgana,
    seat: x.seat,
    passes: String(x.passes),
    reviewer: x.reviewerLine ? `${x.reviewerLine.trim()}\n\n` : '',
    game: String(x.gameIndex + 1),
    history,
    character: NAME[x.deal.characters[x.seat]],
    knowledge: knowledgeOf(x.deal, x.seat),
  }
  return fill(x.template, values)
}

/** One event as a line of text, from `viewer`'s seat. Null for events the viewer cannot see. */
export function renderEvent(e: GameEvent, viewer: Seat): string | null {
  if (!isVisibleTo(e, viewer)) return null
  switch (e.t) {
    case 'start':
      return `Game ${e.game} begins. The first Leader is ${e.leader}.`
    case 'propose':
      return `Quest ${e.quest}, Team proposal ${e.attempt}: ${e.leader} (Leader) proposed ${list(e.team)}. ${e.leader} said: ${quote(e.message)}`
    case 'speak':
      return e.message === null ? `${e.seat} stayed silent.` : `${e.seat} said: ${quote(e.message)}`
    case 'votes': {
      const seats = Object.keys(e.votes) as Seat[]
      const approves = seats.filter((s) => e.votes[s] === 'Approve').length
      const tally = `${approves} to ${seats.length - approves}`
      const each = seats.map((s) => `${s} ${e.votes[s]}`).join(', ')
      return e.approved
        ? `Votes on ${list(e.team)}: ${each}. Approved, ${tally}.`
        : `Votes on ${list(e.team)}: ${each}. Rejected, ${tally}. Rejected Teams in a row this round: ${e.rejectionsInRow} of 5.`
    }
    case 'card':
      return e.auto
        ? `Quest ${e.quest}: your card was played for you: Success (Good players always play Success).`
        : `Quest ${e.quest}: you played ${e.card}.`
    case 'quest': {
      const successes = e.team.length - e.fails
      return `Quest ${e.quest} result: ${successes} Success, ${e.fails} Fail. The Quest ${e.result === 'Success' ? 'succeeded' : 'failed'}.`
    }
    case 'claim':
      return `${e.seat} claimed: ${e.claim}.${e.message ? ` ${e.seat} said: ${quote(e.message)}` : ''}`
    case 'assassinate':
      return `The Assassin (${e.seat}) named ${e.target} as Merlin${e.message ? ` and said: ${quote(e.message)}` : ''}. ${e.correct ? 'That was correct.' : 'That was wrong.'}`
    case 'end': {
      const why = {
        three_fails: 'three Quests failed',
        five_rejections: 'five Teams were rejected in a single round',
        merlin_assassinated: 'the Assassin found Merlin',
        merlin_survived: 'three Quests succeeded and the Assassin did not find Merlin',
      }[e.reason]
      const roles = (Object.keys(e.characters) as Seat[]).map((s) => `${s} ${SHORT[e.characters[s]]}`).join(', ')
      return `Game over: ${e.winner} wins (${why}). Characters: ${roles}.`
    }
  }
}

export function renderEvents(events: readonly GameEvent[], viewer: Seat): string[] {
  return events.map((e) => renderEvent(e, viewer)).filter((l): l is string => l !== null)
}

/**
 * One finished game, fenced by a header and an end line that both carry its
 * number. Without the fence a seat once took its game 1 character for stale
 * memory and doubted the character it was dealt in game 2.
 */
function renderPastGame(g: GameRecord, viewer: Seat, scorecard: boolean): string {
  const n = g.gameIndex + 1
  const lines = [
    `=== Game ${n} (finished) ===`,
    `In game ${n} you were ${NAME[g.deal.characters[viewer]]}.`,
    ...renderEvents(g.events, viewer).map((l) => `- ${l}`),
  ]
  if (scorecard) lines.push('', renderScorecard(g, viewer))
  lines.push(`=== End of game ${n} ===`)
  return lines.join('\n')
}

/**
 * The seat's own record for one game: each card it played, each claim, and
 * whether they matched. Neutral facts only, no praise or blame.
 */
export function renderScorecard(g: GameRecord, viewer: Seat): string {
  const character = g.deal.characters[viewer]
  const lines = [`Scorecard for game ${g.gameIndex + 1}: you were ${NAME[character]}.`]
  const cards = g.events.filter((e) => e.t === 'card' && e.seat === viewer)
  if (cards.length === 0) lines.push('- You were not on any Quest Team.')
  for (const c of cards) {
    if (c.t !== 'card') continue
    const claim = g.events.find((e) => e.t === 'claim' && e.quest === c.quest && e.seat === viewer)
    let said = 'You made no claim.'
    if (claim && claim.t === 'claim') {
      said =
        claim.claim === "I'd rather not say"
          ? `You said "I'd rather not say".`
          : `You claimed ${claim.claim} (${claim.claim === c.card ? 'matched' : 'did not match'}).`
    }
    const played = c.auto ? 'your card was Success (played for you)' : `you played ${c.card}`
    lines.push(`- Quest ${c.quest}: ${played}. ${said}`)
  }
  lines.push(`Your side ${sideOf(character) === g.winner ? 'won' : 'lost'}.`)
  return lines.join('\n')
}

function status(events: readonly GameEvent[]): string {
  const done = events.filter((e) => e.t === 'quest')
  const good = done.filter((e) => e.t === 'quest' && e.result === 'Success').length
  const evil = done.length - good
  return `Quests so far: ${good} succeeded, ${evil} failed.`
}

function instruction(req: Request): string {
  switch (req.kind) {
    case 'propose':
      return (
        `You are the Leader for Quest ${req.quest}. Propose a Team of ${req.size}. ` +
        `Call submit_action with action "propose", team (a list of exactly ${req.size} different players), ` +
        `and message (what you say to the table about your proposal).`
      )
    case 'speak':
      return (
        `Discussion, pass ${req.pass} of ${req.passes}, on ${req.leader}'s proposed Team for Quest ${req.quest}: ${list(req.team)}. ` +
        `Call submit_action with action "speak" and message to say something, or action "pass" to stay silent.`
      )
    case 'vote':
      return (
        `Vote on ${req.leader}'s proposed Team for Quest ${req.quest}: ${list(req.team)}. ` +
        `Call submit_action with action "vote" and vote "Approve" or "Reject". Votes stay secret until everyone has voted.`
      )
    case 'play':
      return (
        `You are on the Team for Quest ${req.quest}. Play your Quest card in secret. ` +
        `Call submit_action with action "play" and card "Success" or "Fail".`
      )
    case 'claim':
      return (
        `Quest ${req.quest} is over. Say publicly which card you played. ` +
        `Call submit_action with action "claim", claim "Success", "Fail", or "I'd rather not say", and optionally message (one sentence).`
      )
    case 'assassinate':
      return (
        `Three Quests succeeded. As the Assassin, name one Good player as Merlin. ` +
        `Call submit_action with action "assassinate", target (one of ${list(req.candidates)}), and optionally message.`
      )
  }
}

/** The last line of every briefing: what the seat must do now. Also repeated after an invalid reply. */
export function renderTurn(viewer: Seat, req: Request): string {
  return `Your turn (${viewer}): ${instruction(req)}`
}

/** One wake: what the seat has not yet seen, then what it must do now. */
export function renderBriefing(unseen: readonly GameEvent[], all: readonly GameEvent[], viewer: Seat, req: Request): string {
  const lines = renderEvents(unseen, viewer)
  const building = req.kind === 'propose' || req.kind === 'speak' || req.kind === 'vote'
  const size = building ? ` Quest ${req.quest} needs a Team of ${req.kind === 'propose' ? req.size : req.team.length}.` : ''
  return [
    lines.length > 0 ? `Since your last turn:\n${lines.map((l) => `- ${l}`).join('\n')}` : 'Nothing new since your last turn.',
    '',
    `${status(all)}${size}`,
    renderTurn(viewer, req),
  ].join('\n')
}

export const RETRY_PREFIX = 'Your last call could not be used:'
