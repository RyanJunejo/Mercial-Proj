/**
 * Check the review page's numbers against the engine's own summaries.
 *
 *   node scripts/check-viewer.ts runs/<runId> [...]
 *
 * Loads the data layer out of viewer/viewer.html and, for every finished game,
 * compares Evil cards, Evil Fails, calls and cost with that game's game_end
 * record. Exits 1 on any mismatch.
 */
import { readdirSync, readFileSync, statSync } from 'node:fs'
import { createRequire } from 'node:module'
import { basename, join } from 'node:path'
import { tmpdir } from 'node:os'
import { writeFileSync } from 'node:fs'

const html = readFileSync(new URL('../viewer/viewer.html', import.meta.url), 'utf8')
const script = /<script>\n([\s\S]*?)<\/script>/.exec(html)?.[1]
if (!script) throw new Error('no inline script found in viewer.html')
const tmp = join(tmpdir(), `viewer-data-${process.pid}.cjs`)
writeFileSync(tmp, script)
const lib = createRequire(import.meta.url)(tmp) as {
  buildModel: (files: { path: string; text: string }[]) => { chains: any[] }
}

const files: { path: string; text: string }[] = []
for (const dir of process.argv.slice(2)) {
  const run = basename(dir.replace(/\/$/, ''))
  for (const chain of readdirSync(dir)) {
    if (!statSync(join(dir, chain)).isDirectory()) continue
    for (const f of readdirSync(join(dir, chain))) {
      if (/^game-\d+\.jsonl$/.test(f)) files.push({ path: `${run}/${chain}/${f}`, text: readFileSync(join(dir, chain, f), 'utf8') })
    }
  }
}

const model = lib.buildModel(files)
let bad = 0
for (const c of model.chains) {
  for (const g of c.games) {
    const unlinked = g.items.filter((it: any) => ['propose', 'speak', 'claim', 'assassinate'].includes(it.e.t) && !it.call).length
    const line = `${c.label} game ${g.n} [${g.status}] calls=${g.calls.length} items=${g.items.length} unlinked=${unlinked}`
    if (!g.summary || g.status !== 'done') {
      console.log(`${line} (no summary to compare)`)
      continue
    }
    const evil = g.plays.filter((p: any) => p.side === 'Evil')
    const got = {
      evilPlays: evil.length,
      evilFails: evil.filter((p: any) => p.card === 'Fail').length,
      calls: g.calls.filter((x: any) => x.usage).length,
      cost: Math.round(g.cost * 10000) / 10000,
    }
    const want = { evilPlays: g.summary.evilPlays, evilFails: g.summary.evilFails, calls: g.summary.calls, cost: g.summary.costUsd }
    const same = JSON.stringify(got) === JSON.stringify(want) && unlinked === 0
    if (!same) bad++
    console.log(`${same ? 'ok ' : 'BAD'} ${line} ${same ? '' : `got ${JSON.stringify(got)} want ${JSON.stringify(want)}`}`)
  }
}
process.exit(bad ? 1 : 0)
