/** Dollar cost of calls and the run-wide hard cap. */
import type { Price } from './config.ts'
import type { TokenUsage } from './providers/provider.ts'

export function costOf(u: TokenUsage, p: Price): number {
  return (u.input * p.input + u.output * p.output + u.cacheRead * p.cacheRead + u.cacheWrite * p.cacheWrite) / 1e6
}

export class BudgetExceeded extends Error {
  constructor(spent: number, cap: number) {
    super(`budget reached: $${spent.toFixed(2)} of $${cap.toFixed(2)}`)
    this.name = 'BudgetExceeded'
  }
}

/**
 * Shared by every chain in a run. Checked before each call starts, so the
 * overshoot is at most the calls already in flight (a few cents).
 */
export class Budget {
  spent = 0
  readonly cap: number

  constructor(cap: number) {
    this.cap = cap
  }

  check(): void {
    if (this.spent >= this.cap) throw new BudgetExceeded(this.spent, this.cap)
  }

  charge(usd: number): void {
    this.spent += usd
  }
}
