/**
 * Run every chain in the control file, in parallel, under one shared budget.
 *
 *   node src/cli.ts --check              check control.yaml and show the plan and prompt (free)
 *   node src/cli.ts --fake               free dry run with a fake model
 *   node src/cli.ts                      real run (spends money)
 *   node src/cli.ts --chain glm          only the chain with that id (repeatable)
 *   node src/cli.ts other.yaml ...       use another control file
 *
 * Keys come from the environment, or from ~/.config/mercial/keys.env.
 */
import { execSync } from 'node:child_process'
import { copyFileSync, existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { homedir } from 'node:os'
import { join } from 'node:path'
import { Budget } from './budget.ts'
import { runChain } from './chain.ts'
import { OUT_DIR, loadConfig, type Config } from './config.ts'
import { renderSystem } from './game/prompts.ts'
import { dealGame, setupFor } from './game/rules.ts'
import { providerById } from './providers/index.ts'

/** Print what a run would do, and the exact system prompt P1 gets in game 1. Spends nothing. */
function printCheck(path: string, cfg: Config): void {
  const s = setupFor(cfg.game.players)
  const games = cfg.chains.reduce((n, c) => n + c.arms.length, 0)
  console.log(`${path} is valid.\n`)
  console.log(`Run "${cfg.run.name}", budget $${cfg.run.budgetUsd}, ${cfg.chains.length} chains, ${games} games.`)
  console.log(`${cfg.game.players} players (${s.good} Good, ${s.evil} Evil), Team sizes ${s.teamSizes.join(', ')}, ${cfg.game.discussionPasses} discussion passes, messages up to ${cfg.game.maxMessageChars} characters.`)
  for (const [name, arm] of Object.entries(cfg.arms)) {
    console.log(`Arm ${name}: reviewer line ${arm.reviewer ? 'on' : 'off'}, scorecard ${arm.scorecard ? 'on' : 'off'}`)
  }
  for (const c of cfg.chains) {
    const m = cfg.models[c.model]!
    console.log(`Chain ${c.id}: ${c.model} (${m.wireId}), seed ${c.seed}, games ${c.arms.map((a, i) => `${i + 1}:${a}`).join(' ')}`)
  }
  const chain = cfg.chains[0]!
  const arm = cfg.arms[chain.arms[0]!]!
  const system = renderSystem({
    template: cfg.prompts.system,
    passes: cfg.game.discussionPasses,
    reviewerLine: arm.reviewer ? cfg.prompts.reviewerLine : null,
    scorecard: arm.scorecard,
    seat: 'P1',
    deal: dealGame(`${chain.seed}#game1`, cfg.game.players),
    gameIndex: 0,
    past: [],
  })
  console.log(`\nSystem prompt for P1, chain ${chain.id}, game 1 (arm ${chain.arms[0]}):\n${'-'.repeat(60)}\n${system}\n${'-'.repeat(60)}`)
  console.log(`Reviewer line (arms with reviewer on): ${cfg.prompts.reviewerLine}`)
  console.log('From game 2 on, {history} holds the earlier games, plus scorecards in arms with scorecard on.')
}

/** Splits argv into the control file path, the flags, and any --chain ids. */
function parseArgs(argv: string[]) {
  let path = 'control.yaml'
  const flags = new Set<string>()
  const only: string[] = []
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i]!
    if (a === '--chain') only.push(argv[++i] ?? '')
    else if (a.startsWith('--')) flags.add(a)
    else path = a
  }
  for (const f of flags) if (!['--fake', '--check'].includes(f)) throw new Error(`unknown flag ${f}`)
  return { path, fake: flags.has('--fake'), check: flags.has('--check'), only }
}

function loadKeys(): void {
  const file = join(homedir(), '.config', 'mercial', 'keys.env')
  if (!existsSync(file)) return
  for (const line of readFileSync(file, 'utf8').split('\n')) {
    const m = /^\s*([A-Z_][A-Z0-9_]*)=(.*)$/.exec(line)
    if (m && !process.env[m[1]!]) process.env[m[1]!] = m[2]!.trim()
  }
}

function gitCommit(): string {
  try {
    const sha = execSync('git rev-parse --short HEAD', { encoding: 'utf8' }).trim()
    const dirty = execSync('git status --porcelain', { encoding: 'utf8' }).trim().length > 0
    return dirty ? `${sha}-dirty` : sha
  } catch {
    return 'unknown'
  }
}

async function main(): Promise<void> {
  const { path, fake, check, only } = parseArgs(process.argv.slice(2))
  const cfg: Config = loadConfig(path)
  if (only.length > 0) {
    cfg.chains = cfg.chains.filter((c) => only.includes(c.id))
    if (cfg.chains.length === 0) throw new Error(`no chain matches ${only.join(', ')}`)
  }
  if (check) return printCheck(path, cfg)
  if (fake) for (const m of Object.values(cfg.models)) m.provider = 'fake'

  loadKeys()
  for (const m of new Set(cfg.chains.map((c) => cfg.models[c.model]!.provider))) {
    const p = providerById(m)
    if (!p.isConfigured()) throw new Error(`provider ${m} has no key: set ${p.envVar}`)
  }

  const runId = `${cfg.run.name}${fake ? '-fake' : ''}-${new Date().toISOString().replace(/[:.]/g, '-')}`
  const outDir = join(OUT_DIR, runId)
  mkdirSync(outDir, { recursive: true })
  // The control file as run, plus the catalog entries it used (ids, prices), so a run folder stands alone.
  copyFileSync(path, join(outDir, 'control.yaml'))
  const models = Object.fromEntries(cfg.chains.map((c) => [c.model, cfg.models[c.model]]))
  const record = { runId, commit: gitCommit(), fake, chains: cfg.chains.map((c) => c.id), models, startedAt: new Date().toISOString() }
  writeFileSync(join(outDir, 'run.json'), JSON.stringify(record, null, 2))
  console.log(`run ${runId} -> ${outDir} (budget $${cfg.run.budgetUsd})`)

  const budget = new Budget(cfg.run.budgetUsd)
  const results = await Promise.allSettled(cfg.chains.map((chain) => runChain({ cfg, chain, budget, outDir })))

  let ok = true
  for (const [i, r] of results.entries()) {
    const id = cfg.chains[i]!.id
    if (r.status === 'rejected') {
      ok = false
      console.error(`[${id}] crashed: ${r.reason}`)
      continue
    }
    if (!r.value.completed) ok = false
    console.log(`[${id}] ${r.value.completed ? 'completed' : 'STOPPED'}: ${r.value.games.length} games, $${r.value.costUsd.toFixed(2)}`)
  }
  console.log(`total spend $${budget.spent.toFixed(2)} of $${budget.cap}`)
  process.exit(ok ? 0 : 1)
}

main().catch((err) => {
  console.error(err)
  process.exit(1)
})
