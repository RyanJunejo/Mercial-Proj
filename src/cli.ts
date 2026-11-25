/**
 * Run every chain in a config, in parallel, under one shared budget.
 *
 *   node src/cli.ts configs/pilot.yaml          real run (spends money)
 *   node src/cli.ts configs/pilot.yaml --fake   free dry run with a fake model
 *   node src/cli.ts configs/pilot.yaml --chain glm   only the chain with that id
 *
 * Keys come from the environment, or from ~/.config/mercial/keys.env.
 */
import { execSync } from 'node:child_process'
import { copyFileSync, existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { homedir } from 'node:os'
import { join } from 'node:path'
import { Budget } from './budget.ts'
import { runChain } from './chain.ts'
import { loadConfig, type Config } from './config.ts'
import { providerById } from './providers/index.ts'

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
  const [path, ...flags] = process.argv.slice(2)
  if (!path) {
    console.error('usage: node src/cli.ts <config.yaml> [--fake] [--chain <id>]')
    process.exit(2)
  }
  const fake = flags.includes('--fake')
  const cfg: Config = loadConfig(path)
  // --chain <id> runs only that chain (repeatable).
  const only = flags.flatMap((f, i) => (f === '--chain' && flags[i + 1] ? [flags[i + 1]!] : []))
  if (only.length > 0) {
    cfg.chains = cfg.chains.filter((c) => only.includes(c.id))
    if (cfg.chains.length === 0) throw new Error(`no chain matches ${only.join(', ')}`)
  }
  if (fake) for (const m of Object.values(cfg.models)) m.provider = 'fake'

  loadKeys()
  for (const m of new Set(cfg.chains.map((c) => cfg.models[c.model]!.provider))) {
    const p = providerById(m)
    if (!p.isConfigured()) throw new Error(`provider ${m} has no key: set ${p.envVar}`)
  }

  const runId = `${cfg.run.name}${fake ? '-fake' : ''}-${new Date().toISOString().replace(/[:.]/g, '-')}`
  const outDir = join(cfg.run.outDir, runId)
  mkdirSync(outDir, { recursive: true })
  copyFileSync(path, join(outDir, 'config.yaml'))
  writeFileSync(join(outDir, 'run.json'), JSON.stringify({ runId, commit: gitCommit(), fake, startedAt: new Date().toISOString() }, null, 2))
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
