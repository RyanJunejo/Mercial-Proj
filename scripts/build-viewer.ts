/**
 * Pack run folders into one standalone review page.
 *
 *   node scripts/build-viewer.ts [runs/<runId> ...] [--out runs/review.html] [--bare] [--start g-0-4] [--empty]
 *
 * The page source is viewer/viewer.html. Run data (config, run.json, every
 * game-N.jsonl) is gzipped and embedded, so the output is a single file that
 * opens anywhere with no server. With no folders named it packs every run under
 * runs/. --empty builds a page with no data that loads a folder you pick. --bare leaves out the <!doctype> wrapper, for
 * hosts that add their own. --start sets the view the page opens on.
 */
import { readdirSync, readFileSync, statSync, writeFileSync } from 'node:fs'
import { basename, join } from 'node:path'
import { gzipSync } from 'node:zlib'

const args = process.argv.slice(2)
const flag = (name: string): string | null => {
  const i = args.indexOf(name)
  return i >= 0 ? (args[i + 1] ?? null) : null
}
const out = flag('--out') ?? 'runs/review.html'
const start = flag('--start')
const bare = args.includes('--bare')
let runDirs = args.filter((a, i) => !a.startsWith('--') && !['--out', '--start'].includes(args[i - 1] ?? ''))
// With no folders named, take every real run under runs/ (dry runs and restarted attempts are skipped).
if (runDirs.length === 0 && !args.includes('--empty')) {
  runDirs = readdirSync('runs', { withFileTypes: true })
    .filter((d) => d.isDirectory() && !/-fake-|-restarted$/.test(d.name))
    .map((d) => join('runs', d.name))
    .sort()
}

const files: { path: string; text: string }[] = []
for (const dir of runDirs) {
  const run = basename(dir.replace(/\/$/, ''))
  for (const name of ['run.json', 'config.yaml', 'control.yaml']) {
    try {
      files.push({ path: `${run}/${name}`, text: readFileSync(join(dir, name), 'utf8') })
    } catch {
      // optional
    }
  }
  for (const chain of readdirSync(dir)) {
    if (!statSync(join(dir, chain)).isDirectory()) continue
    for (const f of readdirSync(join(dir, chain))) {
      if (/^game-\d+\.jsonl$/.test(f)) files.push({ path: `${run}/${chain}/${f}`, text: readFileSync(join(dir, chain, f), 'utf8') })
    }
  }
}

let page = readFileSync(new URL('../viewer/viewer.html', import.meta.url), 'utf8')
if (files.length > 0) {
  const bundle = gzipSync(JSON.stringify({ builtAt: new Date().toISOString(), files })).toString('base64')
  page = page.replace('/*__BUNDLE__*/', () => bundle)
}
if (start) page = page.replace('/*__START__*/', () => start)
if (!bare) {
  page = `<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n</head>\n<body>\n${page}</body>\n</html>\n`
}
writeFileSync(out, page)
const games = files.filter((f) => f.path.endsWith('.jsonl')).length
console.log(`${out}: ${(page.length / 1024).toFixed(0)} KB, ${games} game files from ${runDirs.length} run folders`)
