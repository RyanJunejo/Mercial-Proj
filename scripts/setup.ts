/**
 * Saves an API key where the run command looks for it:
 * ~/.config/mercial/keys.env. That file is outside the repo, so a key can
 * never be committed by accident.
 *
 *   npm run setup                OpenRouter key (one key for every model)
 *   npm run setup -- anthropic   Anthropic key
 *   npm run setup -- fireworks   Fireworks key
 *
 * The key is not shown as it is typed or pasted. An OpenRouter key is then
 * checked with a free request.
 */
import { chmodSync, existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { homedir } from 'node:os'
import { join } from 'node:path'
import { createInterface } from 'node:readline'
import { Writable } from 'node:stream'

const KEYS = {
  openrouter: { env: 'OPENROUTER_API_KEY', name: 'OpenRouter', from: 'https://openrouter.ai/settings/keys' },
  anthropic: { env: 'ANTHROPIC_API_KEY', name: 'Anthropic', from: 'https://console.anthropic.com' },
  fireworks: { env: 'FIREWORKS_API_KEY', name: 'Fireworks', from: 'https://fireworks.ai' },
} as const

/** Reads one line without echoing it to the screen. */
function askHidden(question: string): Promise<string> {
  process.stdout.write(question)
  const muted = new Writable({ write: (_chunk, _encoding, done) => done() })
  const rl = createInterface({ input: process.stdin, output: muted, terminal: process.stdin.isTTY === true })
  return new Promise((resolve) => {
    let answer = ''
    rl.once('line', (line) => {
      answer = line
      rl.close()
    })
    // Also covers input that ends without Enter, such as a key piped in from a file.
    rl.once('close', () => {
      process.stdout.write('\n')
      resolve(answer.trim())
    })
  })
}

/** Asks OpenRouter about the key. Free. Returns a sentence to print, or throws if the key is refused. */
async function checkOpenRouter(key: string): Promise<string> {
  let res: Response
  try {
    res = await fetch('https://openrouter.ai/api/v1/key', { headers: { Authorization: `Bearer ${key}` } })
  } catch {
    return 'Could not reach OpenRouter to check the key, so it was saved unchecked.'
  }
  if (res.status === 401) throw new Error('OpenRouter did not accept that key. Nothing was saved. Copy it again and retry.')
  if (!res.ok) return `OpenRouter answered ${res.status} when checking the key, so it was saved unchecked.`
  const { data } = (await res.json()) as { data?: { limit_remaining?: number | null } }
  const left = data?.limit_remaining
  return typeof left === 'number' ? `OpenRouter accepted the key. $${left.toFixed(2)} left on its limit.` : 'OpenRouter accepted the key.'
}

const which = (process.argv[2] ?? 'openrouter').toLowerCase()
if (!(which in KEYS)) {
  console.error(`Unknown key type "${which}". Use one of: ${Object.keys(KEYS).join(', ')}`)
  process.exit(2)
}
const k = KEYS[which as keyof typeof KEYS]

const key = await askHidden(`Paste your ${k.name} API key and press Enter (it will not be shown).\nNo key yet? ${k.from}\n> `)
if (!key) {
  console.error('No key entered. Nothing was saved.')
  process.exit(1)
}

let note = ''
try {
  if (which === 'openrouter') note = await checkOpenRouter(key)
} catch (err) {
  console.error(err instanceof Error ? err.message : String(err))
  process.exit(1)
}

const dir = join(homedir(), '.config', 'mercial')
const file = join(dir, 'keys.env')
mkdirSync(dir, { recursive: true })
// Keep every other line, replace this key's line.
const kept = existsSync(file) ? readFileSync(file, 'utf8').split('\n').filter((l) => l.trim() !== '' && !l.startsWith(`${k.env}=`)) : []
writeFileSync(file, [...kept, `${k.env}=${key}`].join('\n') + '\n', { mode: 0o600 })
chmodSync(file, 0o600)

if (note) console.log(note)
console.log(`Saved to ${file}`)
console.log('Next: npm run check, then npm run avalon')
