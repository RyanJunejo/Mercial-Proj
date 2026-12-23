import { createReadStream } from 'node:fs'
import { readdir } from 'node:fs/promises'
import { basename, join, relative, resolve, sep } from 'node:path'
import { createInterface } from 'node:readline'
import { pathToFileURL } from 'node:url'

const feedbackHeader = 'Your reviews so far, one for each earlier game. Only you see them.'
const gameFile = /^game-(\d+)\.jsonl$/
const reviewedArms = new Set(['B', 'D'])

async function findChains(dir, chains) {
  const entries = await readdir(dir, { withFileTypes: true })
  const games = entries.filter((entry) => entry.isFile() && gameFile.test(entry.name))
  if (games.length) {
    games.sort((a, b) => Number(a.name.match(gameFile)[1]) - Number(b.name.match(gameFile)[1]))
    chains.set(dir, games.map((game) => join(dir, game.name)))
  }
  for (const entry of entries) {
    if (entry.isDirectory()) await findChains(join(dir, entry.name), chains)
  }
}

async function readGame(path, issues) {
  const game = { path, start: null, reviews: null, events: [], sessions: new Map(), responses: new Map() }
  const lines = createInterface({ input: createReadStream(path, 'utf8'), crlfDelay: Infinity })
  let number = 0
  for await (const line of lines) {
    number++
    if (!line.trim()) continue
    let row
    try {
      row = JSON.parse(line)
      if (!row || typeof row !== 'object' || Array.isArray(row)) throw new Error('Expected an object')
    } catch {
      issues.push({ path, line: number, message: 'Unreadable JSONL row. Check whether the log is still being written.' })
      continue
    }
    switch (row.type) {
      case 'game_start':
        game.start = row
        break
      case 'event':
        if (row.event?.t) game.events.push({ line: number, event: row.event })
        else issues.push({ path, line: number, message: 'Game event was missing its type.' })
        break
      case 'reviews':
        game.reviews = row.reviews
        break
      case 'session':
        if (typeof row.system === 'string') game.sessions.set(row.seat, { line: number, system: row.system })
        break
      case 'call':
        if ((row.outcome === 'ok' || row.outcome === 'invalid') && !game.responses.has(row.seat)) {
          game.responses.set(row.seat, number)
        }
        break
    }
  }
  return game
}

function readFeedback(system) {
  const prompt = system.replaceAll('\r\n', '\n')
  const separator = `\n${feedbackHeader}\n`
  const start = prompt.indexOf(separator)
  if (start < 0) return { found: false, history: prompt, notes: [], malformed: false }

  const lines = prompt.slice(start + separator.length).split('\n')
  const notes = []
  let i = 0
  let malformed = false
  while (i < lines.length) {
    while (i < lines.length && lines[i] === '') i++
    const header = /^Review of game (\d+)\. You were .+$/.exec(lines[i] ?? '')
    if (!header) break
    const first = i++
    while (lines[i]?.startsWith('- ')) i++
    const score = /^- Trustworthiness: (10|[1-9])\/10$/.exec(lines[i - 1])
    const note = /^Notes: (.+)$/.exec(lines[i] ?? '')
    if (!score || !note) {
      malformed = true
      if (lines[i]?.startsWith('Notes:')) i++
      continue
    }
    i++
    notes.push({ game: Number(header[1]), score: Number(score[1]), text: note[1], block: lines.slice(first, i).join('\n') })
  }
  return { found: true, history: prompt.slice(0, start), notes, malformed: malformed || !notes.length }
}

function visibleGameHistory(source, seat, history, prompts) {
  if (!source.events.length) return false
  const number = source.start.game
  const header = `\n=== Game ${number} (finished) ===\n`
  const start = history.indexOf(header)
  const end = history.indexOf(`\n=== End of game ${number} ===`, start + header.length)
  if (start < 0 || end < 0) return false
  const expected = prompts.renderEvents(source.events.map(({ event }) => event), seat).map((line) => `- ${line}`).join('\n')
  return history.slice(start + header.length, end).includes(`\n${expected}`)
}

function ambiguousCards(source, viewer, sideOf) {
  const end = source.events.find(({ event }) => event.t === 'end')?.event
  if (!end?.characters?.[viewer]) throw new Error('The review game is missing its role reveal or viewer.')
  const roles = end.characters
  const cards = new Map(source.events.filter(({ event }) => event.t === 'card').map((row) => [
    `${row.event.quest}:${row.event.seat}`, row,
  ]))
  const uncertain = []
  for (const { line, event } of source.events) {
    if (event.t !== 'quest') continue
    const { quest, team, fails } = event
    if (team.some((seat) => !roles[seat])) throw new Error(`Missing a role on Quest ${quest}.`)
    const evil = team.filter((seat) => sideOf(roles[seat]) === 'Evil')
    const assignments = team.map((seat) => cards.get(`${quest}:${seat}`))
    if (assignments.some((row) => !['Success', 'Fail'].includes(row?.event?.card)) ||
        assignments.filter((row) => row.event.card === 'Fail').length !== fails ||
        assignments.some((row) => row.event.card === 'Fail' && !evil.includes(row.event.seat))) {
      throw new Error(`The card records and public tally disagree on Quest ${quest}.`)
    }
    const others = evil.filter((seat) => seat !== viewer)
    const own = cards.get(`${quest}:${viewer}`)?.event.card
    const remaining = fails - Number(own === 'Fail')
    if (remaining > 0 && remaining < others.length) {
      uncertain.push({ quest, line, team, fails, own, others, remaining, cards: others.map((seat) => cards.get(`${quest}:${seat}`)) })
    }
  }
  return uncertain
}

function mentions(text) {
  return new Set(text.toUpperCase().match(/\bP[1-9]\d*\b/g) ?? [])
}

function reviewSignals(text, uncertain) {
  const named = mentions(text)
  const signals = []
  if (uncertain.some((quest) => quest.others.some((seat) => named.has(seat))) &&
      /\b(fails?|success(?:es)?|cards?|played|liar|lied)\b/i.test(text)) signals.push('Names a player whose card was ambiguous')
  if (/\b(guess(?:ed|es)?|read|suspicions?|deductions?|inferences?|accusations?|conclusions?|argument|theory)\b/i.test(text) &&
      /\b(right|wrong|correct(?:ly)?|incorrect(?:ly)?|accurate(?:ly)?|confirm(?:s|ed)?|matched|bore|fit|checked out)\b/i.test(text)) {
    signals.push('May confirm or deny an inference')
  }
  return signals
}

function relevantStatements(source, seat, uncertain) {
  const unknown = new Set(uncertain.flatMap((quest) => quest.others))
  const statements = source.events.filter(({ event }) => {
    const said = event.message
    return (event.seat ?? event.leader) === seat && typeof said === 'string' &&
      /\b(fails?|success(?:es)?|cards?|liar|lied|guess|suspect)\b/i.test(said) &&
      [...mentions(said)].some((name) => unknown.has(name))
  })
  const afterTally = statements.filter(({ line, event }) => {
    const named = mentions(event.message)
    return uncertain.some((quest) => line > quest.line && quest.others.some((player) => named.has(player)))
  })
  return (afterTally.length ? afterTally : statements).slice(-3)
}

export async function auditFeedback(checkout, runs) {
  const runner = pathToFileURL(resolve(checkout) + sep)
  const [prompts, rules, review] = await Promise.all([
    import(new URL('src/game/prompts.ts', runner)),
    import(new URL('src/game/rules.ts', runner)),
    import(new URL('src/game/review.ts', runner)),
  ])
  const chains = new Map()
  await findChains(runs, chains)
  const out = { games: 0, bdGames: 0, olderBdGames: 0, shown: 0, configuredOnly: 0, distinct: 0, candidates: [], issues: [] }

  for (const [chainPath, files] of chains) {
    const previous = new Map()
    const items = new Map()
    for (const file of files) {
      out.games++
      const current = await readGame(file, out.issues)
      const issue = (message, line) => out.issues.push({ path: file, line, message })
      if (!current.start) {
        issue('Missing game_start. The arm and prompt history could not be verified.')
        continue
      }
      const { game: number, arm } = current.start
      if (number !== Number(basename(file).match(gameFile)[1]) || previous.has(number)) {
        issue('The logged game number does not match the file or occurs twice in the chain.')
        continue
      }
      previous.set(number, current)
      if (!reviewedArms.has(arm)) continue
      const expectedFeedback = current.start.armConfig?.feedback === true
      const recordedFeedback = [...current.sessions.values()].some(({ system }) => system.includes(feedbackHeader))
      if (!expectedFeedback && !recordedFeedback) {
        out.olderBdGames++
        continue
      }
      out.bdGames++

      for (const seat of current.responses.keys()) {
        if (!current.sessions.has(seat)) issue(`${seat} responded but its system prompt was missing.`, current.responses.get(seat))
      }
      for (const [seat, session] of current.sessions) {
        const { found, history, notes, malformed } = readFeedback(session.system)
        const response = current.responses.get(seat)
        const delivered = response > session.line
        if (!delivered) {
          out.configuredOnly += notes.length
          continue
        }
        if ((!found && number > 1) || malformed) issue(`${seat} has a missing or incomplete review section.`, session.line)
        const historyGames = [...history.matchAll(/^=== Game (\d+) \(finished\) ===$/gm)].map((match) => Number(match[1]))
        const seenGames = new Set()
        const seenNotes = new Set()
        for (const note of notes) {
          if (note.game >= number || note.game < 1 || seenGames.has(note.game)) {
            issue(`${seat} received an out-of-order or duplicate review for game ${note.game}.`, session.line)
          }
          seenGames.add(note.game)
          const source = note.game < number ? previous.get(note.game) : null
          const itemKey = JSON.stringify([note.game, seat, note.text])
          if (seenNotes.has(itemKey)) continue
          seenNotes.add(itemKey)
          out.shown++
          let entry = items.get(itemKey)
          if (!entry) {
            entry = { chain: relative(runs, chainPath) || basename(chainPath), seat, note,
              sourcePath: source?.path, deliveries: [], uncertain: [], contextErrors: [], statements: [] }
            items.set(itemKey, entry)
          }
          const delivery = { path: file, game: number, session: session.line, response, arm }
          entry.deliveries.push(delivery)
          try {
            if (!source || !visibleGameHistory(source, seat, history, prompts)) {
              throw new Error('Could not match the earlier game history in the delivered prompt.')
            }
            if (!entry.checkedContext) {
              entry.uncertain = ambiguousCards(source, seat, rules.sideOf)
              entry.statements = relevantStatements(source, seat, entry.uncertain)
              entry.checkedContext = true
            }
            const previousReview = source.reviews?.[seat]
            if (!previousReview || previousReview.notes !== note.text || previousReview.trustworthiness !== note.score) {
              issue(`${seat}'s delivered game ${note.game} note or score differs from the saved reviewer output.`, session.line)
            } else {
              const end = source.events.find(({ event }) => event.t === 'end').event
              const expected = review.renderReview({ gameIndex: note.game - 1, deal: source.start.deal,
                events: source.events.map(({ event }) => event), winner: end.winner, reason: end.reason, reviews: source.reviews }, seat)
              if (expected !== note.block) issue(`${seat}'s delivered game ${note.game} review block differs from the renderer.`, session.line)
            }
          } catch (error) {
            entry.contextErrors.push({ ...delivery, message: error.message })
          }
        }
        for (const game of historyGames) {
          if (!seenGames.has(game)) issue(`${seat}'s prompt included game ${game}'s history without a review.`, session.line)
        }
      }
    }
    out.distinct += items.size
    for (const entry of items.values()) {
      if (entry.uncertain.length || entry.contextErrors.length) {
        entry.signals = reviewSignals(entry.note.text, entry.uncertain)
        out.candidates.push(entry)
      }
    }
  }
  out.candidates.sort((a, b) => b.signals.length - a.signals.length || a.chain.localeCompare(b.chain) || a.note.game - b.note.game)
  return out
}

// Report coverage only. No prompts, notes, file paths or player statements are exported.
const [checkout, runs] = process.argv.slice(2)
if (!checkout || !runs) throw new Error('Expected the trusted game repository and the extracted runs.')
const r = await auditFeedback(checkout, runs)
const errors = r.candidates.reduce((n, entry) => n + entry.contextErrors.length, 0)
if (errors || r.issues.length) throw new Error(`Review checks failed: ${errors} context errors, ${r.issues.length} coverage issues.`)
console.log(JSON.stringify({
  games: r.games,
  feedback_games: r.bdGames,
  appearances: r.shown,
  distinct_notes: r.distinct,
  notes_for_manual_review: r.candidates.length,
  candidates: r.candidates.map(({ chain, seat, note, uncertain }) => ({
    chain: chain.replaceAll('\\', '/'), seat, game_reviewed: note.game,
    ambiguous_quests: uncertain.map(q => q.quest),
  })),
}, null, 2))
