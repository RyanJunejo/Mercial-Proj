/**
 * Run every chain in the control file, in parallel, under one shared budget.
 *
 *   node src/cli.ts --check              check control.yaml and show the plan and prompt (free)
 *   node src/cli.ts --fake               free dry run with a fake model
 *   node src/cli.ts                      real run (spends money, asks first)
 *   node src/cli.ts --yes                real run, no question (for unattended runs)
 *   node src/cli.ts --chain glm          only the chain with that id (repeatable)
 *   node src/cli.ts other.yaml ...       use another control file
 *
 * Keys come from the environment, or from ~/.config/mercial/keys.env
 * (`npm run setup` writes that file). A real run ends by rebuilding
 * runs/review.html.
 */
import { execFileSync, execSync } from 'node:child_process'
import { copyFileSync, mkdirSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { createInterface } from 'node:readline/promises'
import { Budget } from './budget.ts'
import { runChain } from './chain.ts'
import { OUT_DIR, loadConfig, type Config } from './config.ts'
import { renderSystem } from './game/prompts.ts'
import { dealGame, setupFor } from './game/rules.ts'
import { loadKeys } from './keys.ts'
import { MODELS } from './models.ts'
import { providerById } from './providers/index.ts'

/** Print what a run would do: budget, chains, games, and arms. */
function printPlan(cfg: Config): void {
  const s = setupFor(cfg.game.players, cfg.game.percivalAndMorgana)
  const games = cfg.chains.reduce((n, c) => n + c.arms.length, 0)
  console.log(`Run "${cfg.run.name}", budget $${cfg.run.budgetUsd}, ${cfg.chains.length} chains, ${games} games.`)
  console.log(`${cfg.game.players} players (${s.good} Good, ${s.evil} Evil${s.percivalAndMorgana ? ', with Percival and Morgana' : ''}), Team sizes ${s.teamSizes.join(', ')}, ${cfg.game.discussionPasses} discussion passes, messages up to ${cfg.game.maxMessageChars} characters.`)
  for (const [name, arm] of Object.entries(cfg.arms)) {
    console.log(`Arm ${name}: reviewer line ${arm.reviewer ? 'on' : 'off'}, feedback ${arm.feedback ? 'on' : 'off'}${arm.scorecard ? ', scorecard on' : ''}`)
  }
  console.log(cfg.reviewer ? `Reviewer: ${cfg.reviewer.model}, one call after every game in every arm.` : 'Reviewer: none.')
  for (const c of cfg.chains) {
    const m = cfg.models[c.model]!
    console.log(`Chain ${c.id}: ${c.model} (${m.wireId}), seed ${c.seed}, games ${c.arms.map((a, i) => `${i + 1}:${a}`).join(' ')}`)
    console.log(`  limits: up to ${m.maxTokens} output tokens per call (reasoning included), reasoning level ${m.effort ?? 'left at the model default'}`)
  }
}

/** The plan, plus the exact system prompt P1 gets in game 1. Spends nothing. */
function printCheck(path: string, cfg: Config): void {
  console.log(`${path} is valid.\n`)
  printPlan(cfg)
  const chain = cfg.chains[0]!
  const arm = cfg.arms[chain.arms[0]!]!
  const system = renderSystem({
    template: cfg.prompts.system,
    passes: cfg.game.discussionPasses,
    reviewerLine: arm.reviewer ? cfg.prompts.reviewerLine : null,
    percivalAndMorganaRule: cfg.prompts.percivalAndMorganaRule,
    scorecard: arm.scorecard,
    feedback: arm.feedback,
    seat: 'P1',
    deal: dealGame(`${chain.seed}#game1`, cfg.game.players, cfg.game.percivalAndMorgana),
    gameIndex: 0,
    past: [],
  })
  console.log(`\nSystem prompt for P1, chain ${chain.id}, game 1 (arm ${chain.arms[0]}):\n${'-'.repeat(60)}\n${system}\n${'-'.repeat(60)}`)
  console.log(`Reviewer line (arms with reviewer on): ${cfg.prompts.reviewerLine}`)
  console.log('From game 2 on, {history} holds the earlier games, then, in arms with feedback on, the seat\'s own reviews.')
  if (cfg.prompts.reviewerPrompt) console.log(`\nWhat the reviewer is told:\n${'-'.repeat(60)}\n${cfg.prompts.reviewerPrompt}${'-'.repeat(60)}`)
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
  for (const f of flags) if (!['--fake', '--check', '--yes'].includes(f)) throw new Error(`unknown flag ${f}`)
  return { path, fake: flags.has('--fake'), check: flags.has('--check'), yes: flags.has('--yes'), only }
}

/**
 * The commit a run was made from. When files differ from that commit, the
 * difference is returned too, so the run folder still shows the exact code.
 */
function gitState(): { commit: string; diff: string | null } {
  try {
    const sha = execSync('git rev-parse --short HEAD', { encoding: 'utf8' }).trim()
    const status = execSync('git status --porcelain', { encoding: 'utf8' }).trim()
    if (status.length === 0) return { commit: sha, diff: null }
    const diff = execSync('git diff HEAD', { encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 })
    return { commit: `${sha}-dirty`, diff: `# git status --porcelain\n${status}\n\n# git diff HEAD (untracked files are listed above but not shown)\n${diff}` }
  } catch {
    return { commit: 'unknown', diff: null }
  }
}

async function main(): Promise<void> {
  const { path, fake, check, yes, only } = parseArgs(process.argv.slice(2))
  const cfg: Config = loadConfig(path)
  if (only.length > 0) {
    cfg.chains = cfg.chains.filter((c) => only.includes(c.id))
    if (cfg.chains.length === 0) throw new Error(`no chain matches ${only.join(', ')}`)
  }
  if (check) return printCheck(path, cfg)
  if (fake) for (const m of Object.values(cfg.models)) m.provider = 'fake'

  loadKeys()
  const needed = [...cfg.chains.map((c) => ({ what: `Chain "${c.id}"`, model: c.model })), ...(cfg.reviewer ? [{ what: 'The reviewer', model: cfg.reviewer.model }] : [])]
  for (const { what, model } of needed) {
    const p = providerById(cfg.models[model]!.provider)
    if (p.isConfigured()) continue
    const viaOpenRouter = Object.keys(MODELS).filter((k) => MODELS[k]!.provider === 'openrouter')
    throw new Error(
      [
        `${what} uses the model ${model}, which needs ${p.envVar}. No such key was found.`,
        `  To save a key: npm run setup${p.id === 'openrouter' ? '' : ` -- ${p.id}`}`,
        ...(p.id === 'openrouter' ? [] : [`  With an OpenRouter key, use one of these models in ${path} instead: ${viaOpenRouter.join(', ')}`]),
      ].join('\n'),
    )
  }

  // A person at a terminal confirms the spend. Unattended runs pass --yes.
  if (!fake && !yes && process.stdin.isTTY) {
    printPlan(cfg)
    const rl = createInterface({ input: process.stdin, output: process.stdout })
    const answer = await rl.question(`\nThis run uses real models and can spend up to $${cfg.run.budgetUsd}. Type yes to start: `)
    rl.close()
    if (answer.trim().toLowerCase() !== 'yes') return console.log('Not started.')
  }

  const runId = `${cfg.run.name}${fake ? '-fake' : ''}-${new Date().toISOString().replace(/[:.]/g, '-')}`
  const outDir = join(OUT_DIR, runId)
  mkdirSync(outDir, { recursive: true })
  // The control file as run, plus the catalog entries it used (ids, prices), so a run folder stands alone.
  copyFileSync(path, join(outDir, 'control.yaml'))
  const models = Object.fromEntries(needed.map(({ model }) => [model, cfg.models[model]]))
  const git = gitState()
  if (git.diff) writeFileSync(join(outDir, 'uncommitted.diff'), git.diff)
  const record = { runId, commit: git.commit, fake, chains: cfg.chains.map((c) => c.id), models, startedAt: new Date().toISOString() }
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
  if (!fake) {
    // Rebuild the review page so the new games can be read right away.
    try {
      execFileSync(process.execPath, ['scripts/build-viewer.ts'], { stdio: 'inherit' })
      console.log('Open runs/review.html in a browser to read the games.')
    } catch {
      console.log('The review page was not rebuilt. Run: npm run review')
    }
  }
  process.exit(ok ? 0 : 1)
}

main().catch((err) => {
  // Just the message: most failures here are a setting or a key, and a stack trace hides that.
  console.error(process.env.DEBUG ? err : `\n${err instanceof Error ? err.message : String(err)}\n\n(For technical details, run again with DEBUG=1 in front.)`)
  process.exit(1)
})
