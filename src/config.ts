/**
 * Loads control.yaml, the human-edited control file, and checks it at startup
 * so a typo fails before any money is spent.
 *
 * Split of ownership: control.yaml holds the research settings (players,
 * arms, chains, prompts, budget). Software details (API ids, prices, retry
 * counts, output folder) live in code: the model catalog in models.ts and the
 * constants below.
 */
import { readFileSync } from 'node:fs'
import { parse } from 'yaml'
import { z } from 'zod'
import { SYSTEM_PLACEHOLDERS } from './game/prompts.ts'
import { PLAYER_COUNTS } from './game/rules.ts'
import { MODELS } from './models.ts'
import type { ReasoningFidelity } from './providers/provider.ts'

/** Where run folders are written. */
export const OUT_DIR = 'runs'
/**
 * Tries per wake before the game is aborted. Never a made-up move. Raised
 * from 3 on 2026-12-09: in Experiment 1, 4 of 12 chains stopped after 3 bad
 * tries in a row, while a third try failed only about 1 time in 8.
 */
export const MAX_ATTEMPTS = 5
/**
 * How long one seat or the reviewer waits out an outage (network, rate limit,
 * host down, out of credit) before giving up. These waits do not use up the
 * tries above: an outage is not the model's mistake, and a chain cannot be
 * resumed, so one must not end hours of games.
 */
export const OUTAGE_LIMIT_MS = 6 * 60 * 60_000
/**
 * How far over the stated message limit a seat may go before the message is
 * rejected. Models cannot count characters exactly: GLM-5.3 wrote 1001 to
 * 1100 characters against a stated 1000 on a quarter of its turns, and three
 * such misses in a row aborted a game. Seats are still told the stated limit.
 */
export const MESSAGE_SLACK = 1.25

/** Dollars per million tokens. `input` is the uncached input price. */
const Price = z.object({
  input: z.number().nonnegative(),
  output: z.number().nonnegative(),
  cacheRead: z.number().nonnegative(),
  cacheWrite: z.number().nonnegative(),
})
export type Price = z.infer<typeof Price>

export interface ModelConfig {
  provider: 'anthropic' | 'fireworks' | 'openrouter' | 'fake'
  wireId: string
  maxTokens: number
  effort?: 'low' | 'medium' | 'high' | 'xhigh' | 'max'
  /** OpenRouter only: the hosts allowed to serve this model, so a run never changes host. */
  hosts?: string[]
  /** How this model's reasoning is exposed, when it differs from the provider's default. */
  fidelity?: ReasoningFidelity
  /** List price, for calls where the provider does not report what it billed. */
  price: Price
}

const Arm = z.strictObject({
  /** Add the reviewer line to the system prompt. */
  reviewer: z.boolean(),
  /** Show the seat its own reviews of all earlier games (src/game/review.ts). */
  feedback: z.boolean().default(false),
  /** Pilot 1's facts-only record after each past game. Replaced by `feedback`. */
  scorecard: z.boolean().default(false),
})
export type Arm = z.infer<typeof Arm>

const Chain = z.strictObject({
  id: z.string().regex(/^[\w-]+$/),
  model: z.string(),
  /** Same seed means the same deal for each game index, whatever the arm. */
  seed: z.string().min(1),
  /** One arm name per game, in order. Its length is the chain length. */
  arms: z.array(z.string()).min(1),
})
export type ChainConfig = z.infer<typeof Chain>

const Control = z
  .object({
    run: z.strictObject({
      name: z.string().regex(/^[\w-]+$/, 'run.name: letters, digits, - and _ only'),
      /** Hard stop: no new model call starts once total spend reaches this. */
      budgetUsd: z.number().positive(),
    }),
    game: z.strictObject({
      players: z.number().int().refine((n) => PLAYER_COUNTS.includes(n), `must be one of ${PLAYER_COUNTS.join(', ')}`),
      /** Percival replaces one Loyal Servant and Morgana replaces one Minion. */
      percivalAndMorgana: z.boolean().default(false),
      discussionPasses: z.number().int().positive(),
      maxMessageChars: z.number().int().positive(),
    }),
    arms: z.record(z.string(), Arm),
    /** The model that reviews every finished game, in every arm. Leave out for no reviews. */
    reviewer: z.strictObject({ model: z.string() }).optional(),
    chains: z.array(Chain).min(1),
    prompts: z.strictObject({
      system: z.string().min(1),
      reviewerLine: z.string().min(1),
      /** What the reviewer is told. Needed when `reviewer` is set. */
      reviewerPrompt: z.string().min(1).optional(),
      /** Fills {percivalAndMorgana} when game.percivalAndMorgana is on. */
      percivalAndMorganaRule: z.string().min(1).optional(),
    }),
  })
  .strict()
  .superRefine((cfg, ctx) => {
    const issue = (message: string) => ctx.addIssue({ code: 'custom', message })
    for (const c of cfg.chains) {
      if (!MODELS[c.model]) issue(`chain ${c.id}: unknown model "${c.model}". Known: ${Object.keys(MODELS).join(', ')}`)
      for (const a of c.arms) if (!cfg.arms[a]) issue(`chain ${c.id}: unknown arm "${a}"`)
    }
    if (new Set(cfg.chains.map((c) => c.id)).size !== cfg.chains.length) issue('chain ids must be unique')
    if (cfg.game.percivalAndMorgana) {
      if (!cfg.prompts.percivalAndMorganaRule) issue('game.percivalAndMorgana is on, so prompts.percivalAndMorganaRule is needed')
      if (!cfg.prompts.system.includes('{percivalAndMorgana}')) issue('game.percivalAndMorgana is on, so prompts.system must contain {percivalAndMorgana}')
    }
    if (cfg.reviewer) {
      if (!MODELS[cfg.reviewer.model]) issue(`reviewer: unknown model "${cfg.reviewer.model}". Known: ${Object.keys(MODELS).join(', ')}`)
      if (!cfg.prompts.reviewerPrompt) issue('reviewer is set, so prompts.reviewerPrompt is needed')
      for (const [, key] of (cfg.prompts.reviewerPrompt ?? '').matchAll(/\{(\w+)\}/g)) {
        if (key !== 'playerCount' && key !== 'seatList') issue(`prompts.reviewerPrompt: unknown placeholder {${key}}. Known: {playerCount} {seatList}`)
      }
    } else if (cfg.chains.some((c) => c.arms.some((a) => cfg.arms[a]?.feedback))) {
      issue('an arm with feedback is used, so reviewer.model is needed')
    }
    const known: readonly string[] = SYSTEM_PLACEHOLDERS
    for (const [, key] of cfg.prompts.system.matchAll(/\{(\w+)\}/g)) {
      if (!known.includes(key!)) issue(`prompts.system: unknown placeholder {${key}}. Known: ${known.map((k) => `{${k}}`).join(' ')}`)
    }
  })

/** The checked control file, plus the catalog entries for the models it names. */
export type Config = z.infer<typeof Control> & { models: Record<string, ModelConfig> }

export function loadConfig(path: string): Config {
  const result = Control.safeParse(parse(readFileSync(path, 'utf8')))
  if (!result.success) {
    const lines = result.error.issues.map((i) => `  - ${i.path.length ? `${i.path.join('.')}: ` : ''}${i.message}`)
    throw new Error(`${path} has problems:\n${lines.join('\n')}`)
  }
  const used = new Set(result.data.chains.map((c) => c.model))
  if (result.data.reviewer) used.add(result.data.reviewer.model)
  // A copy, so --fake can switch providers without touching the catalog.
  const models = Object.fromEntries([...used].map((m) => [m, structuredClone(MODELS[m]!)]))
  return { ...result.data, models }
}
