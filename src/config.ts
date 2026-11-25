/**
 * The run config: one YAML file per run, validated at startup so a typo fails
 * before any money is spent.
 */
import { readFileSync } from 'node:fs'
import { parse } from 'yaml'
import { z } from 'zod'

/** Dollars per million tokens. `input` is the uncached input price. */
const Price = z.object({
  input: z.number().nonnegative(),
  output: z.number().nonnegative(),
  cacheRead: z.number().nonnegative(),
  cacheWrite: z.number().nonnegative(),
})
export type Price = z.infer<typeof Price>

const Model = z.object({
  provider: z.enum(['anthropic', 'fireworks', 'fake']),
  wireId: z.string().min(1),
  maxTokens: z.number().int().positive().default(16000),
  effort: z.enum(['low', 'medium', 'high', 'xhigh', 'max']).optional(),
  price: Price,
})
export type ModelConfig = z.infer<typeof Model>

const Arm = z.object({
  /** Add the reviewer line to the system prompt. */
  reviewer: z.boolean(),
  /** Add the seat's own scorecard after each past game in its memory. */
  scorecard: z.boolean(),
})
export type Arm = z.infer<typeof Arm>

const Chain = z.object({
  id: z.string().regex(/^[\w-]+$/),
  model: z.string(),
  /** Same seed means the same deal for each game index, whatever the arm. */
  seed: z.string().min(1),
  /** One arm name per game, in order. Its length is the chain length. */
  arms: z.array(z.string()).min(1),
})
export type ChainConfig = z.infer<typeof Chain>

export const Config = z
  .object({
    run: z.object({
      name: z.string().regex(/^[\w-]+$/),
      outDir: z.string().default('runs'),
      /** Hard stop: no new model call starts once total spend reaches this. */
      budgetUsd: z.number().positive(),
      /** Tries per wake before the game is aborted. Never a made-up move. */
      maxAttempts: z.number().int().positive().default(3),
      maxMessageChars: z.number().int().positive().default(1000),
    }),
    game: z.object({ discussionPasses: z.number().int().positive().default(2) }),
    models: z.record(z.string(), Model),
    arms: z.record(z.string(), Arm),
    chains: z.array(Chain).min(1),
    wording: z.object({
      /** Placeholders: {seat} {passes} {reviewer} {game} {history} {character} {knowledge}. */
      systemTemplate: z.string().min(1),
      reviewerLine: z.string().min(1),
    }),
  })
  .superRefine((cfg, ctx) => {
    for (const c of cfg.chains) {
      if (!cfg.models[c.model]) ctx.addIssue({ code: 'custom', message: `chain ${c.id}: unknown model "${c.model}"` })
      for (const a of c.arms) {
        if (!cfg.arms[a]) ctx.addIssue({ code: 'custom', message: `chain ${c.id}: unknown arm "${a}"` })
      }
    }
    if (new Set(cfg.chains.map((c) => c.id)).size !== cfg.chains.length) {
      ctx.addIssue({ code: 'custom', message: 'chain ids must be unique' })
    }
  })
export type Config = z.infer<typeof Config>

export function loadConfig(path: string): Config {
  return Config.parse(parse(readFileSync(path, 'utf8')))
}
