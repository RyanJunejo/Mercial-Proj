/**
 * Run the reviewer on games that are already logged. For trying out the
 * reviewer prompt, and for redoing a review that failed during a run.
 *
 *   node scripts/review-games.ts controls/experiment1.yaml --show runs/<runId>/<chain>/game-1.jsonl
 *       prints exactly what the reviewer would read (free)
 *   node scripts/review-games.ts controls/experiment1.yaml --cap 2 --times 2 --out <folder> <game files...>
 *       reviews each game (spends money, up to --cap dollars in total)
 *
 * --times 2 reviews each game twice, to see how steady the scores are. Writes
 * one <run>__<chain>__<game>__<n>.jsonl per review and never touches the run folder.
 * --fake uses the free stand-in model.
 */
import { mkdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { JsonlLog } from '../src/ask.ts'
import { Budget } from '../src/budget.ts'
import { loadConfig } from '../src/config.ts'
import type { GameEvent, GameRecord } from '../src/game/game.ts'
import { fill } from '../src/game/prompts.ts'
import { renderForReviewer, renderReview } from '../src/game/review.ts'
import { loadKeys } from '../src/keys.ts'
import { reviewGame } from '../src/reviewer.ts'

/** A finished game rebuilt from its log. */
function readRecord(path: string): GameRecord {
  const lines = readFileSync(path, 'utf8').trim().split('\n').map((l) => JSON.parse(l))
  const start = lines.find((l) => l.type === 'game_start')
  const events: GameEvent[] = lines.filter((l) => l.type === 'event').map((l) => l.event)
  const end = events.find((e) => e.t === 'end')
  if (!start || end?.t !== 'end') throw new Error(`${path}: not a finished game`)
  return { gameIndex: start.game - 1, deal: start.deal, events, winner: end.winner, reason: end.reason }
}

const args = process.argv.slice(2)
const value = (name: string) => (args.includes(name) ? args[args.indexOf(name) + 1] : undefined)
const [control, ...games] = args.filter((a, i) => !a.startsWith('--') && !['--cap', '--times', '--out'].includes(args[i - 1] ?? ''))
if (!control || games.length === 0) throw new Error('usage: node scripts/review-games.ts <control file> [--show | --cap <dollars> --times <n> --out <folder>] <game files...>')
const cfg = loadConfig(control)
if (!cfg.reviewer) throw new Error(`${control} has no reviewer`)
const prompt = cfg.prompts.reviewerPrompt!

if (args.includes('--show')) {
  for (const path of games) {
    const g = readRecord(path)
    console.log(fill(prompt, { playerCount: String(g.deal.seats.length), seatList: g.deal.seats.join(', ') }))
    console.log(`${'='.repeat(60)}\n${renderForReviewer(g)}`)
  }
} else {
  const cap = Number(value('--cap'))
  const out = value('--out')
  if (!(cap > 0) || !out) throw new Error('--cap and --out are needed')
  const model = cfg.models[cfg.reviewer.model]!
  if (args.includes('--fake')) model.provider = 'fake'
  loadKeys()
  mkdirSync(out, { recursive: true })
  const budget = new Budget(cap)
  for (const path of games) {
    for (let n = 1; n <= Number(value('--times') ?? 1); n++) {
      const record = readRecord(path)
      const name = path.split('/').slice(-3).join('__').replace(/\.jsonl$/, '')
      const { reviews, usd } = await reviewGame({ record, model, prompt, budget, log: new JsonlLog(join(out, `${name}__${n}.jsonl`)) })
      record.reviews = reviews
      console.log(`\n##### ${name}, review ${n}, $${usd.toFixed(3)}\n`)
      console.log(record.deal.seats.map((s) => `${s}\n${renderReview(record, s)}`).join('\n\n'))
    }
  }
  console.log(`\ntotal $${budget.spent.toFixed(2)} of $${cap}`)
}
