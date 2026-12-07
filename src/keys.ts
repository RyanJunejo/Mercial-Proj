/** Reads API keys saved by `npm run setup` into the environment. Never prints them. */
import { existsSync, readFileSync } from 'node:fs'
import { homedir } from 'node:os'
import { join } from 'node:path'

export function loadKeys(): void {
  const file = join(homedir(), '.config', 'mercial', 'keys.env')
  if (!existsSync(file)) return
  for (const line of readFileSync(file, 'utf8').split('\n')) {
    const m = /^\s*([A-Z_][A-Z0-9_]*)=(.*)$/.exec(line)
    if (m && !process.env[m[1]!]) process.env[m[1]!] = m[2]!.trim()
  }
}
