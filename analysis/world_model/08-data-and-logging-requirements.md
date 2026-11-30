# Data and logging requirements

Current analysis envelope: `runs/<runId>/<chain>/game-N.jsonl`, run metadata and control snapshots, and per-chain summaries. Older pilot runs use `config.yaml` and slimmer metadata. Event order is file order. Call records are responses or failures and can interleave during sealed batches.

| Requirement | Class | Current source / derivation |
|---|---|---|
| Run, chain, one-based index | Direct | `run.json.runId`, `game_start.chain/game`. Combine for a unique ID. |
| Table settings, version, model | Direct with legacy gaps | Saved control/config, `run.json.commit/models`, header `model/wireId/provider`. Older runs lack the full model catalog snapshot. |
| Deal, seed, roles, leader | Direct | `game_start.deal.{seed,characters,firstLeader}`; public `start.leader`. Older deals lack `seats`. |
| Phase, quest, actor | Direct and derivable | `event.t/quest`, `call.request.kind/quest`, seat and proposer fields, ordered event cursor. Terminal and assassination events have no quest index. |
| Attempt, team, vote, streak | Direct and derivable | `propose.{attempt,leader,team}`, `votes.{team,votes,approved,rejectionsInRow}`. Associate each vote batch to the pending proposal using order and quest. |
| Stable event, proposal, decision IDs | Missing | File-line indices and constructed composite keys work offline. Shared IDs across events/calls and explicit event-cursor offsets are absent. |
| Private cards and public outcomes | Direct | `card.{quest,seat,card,auto}`, public `quest.{team,fails,result}`. Keep attributed cards private. |
| Sealed pending actions | Partially direct | Accepted call tool responses can show pending decisions. Committed ballot/card rows are emitted after batch completion. Exact transient state on process interruption can be incomplete. |
| Running score and claim context | Derivable | Fold committed quest events. Determine third-Fail and third-Success flags before processing claims. |
| Claims, discussion, behavioural features | Direct and derivable | `claim.{quest,seat,claim,message}`, `speak.{pass,seat,message}` and other public messages. Join by game/quest/seat for contradictions and count eligible opportunities. |
| Delivered information, memory and legal actions | Direct and derivable | `session.{seat,character,system,tools}`, `call.{briefing,request,attempt,toolCall,outcome}`. Provider adapters determine retained session messages. Provider-error records may omit briefing and response fields. |
| Treatment intended and delivered | Direct and derivable | `game_start.arm/armConfig`, exact text in `session.system`. Derive reviewer wording and count scorecards per seat. A reviewer assessment or new evaluative feedback is absent from the current intervention. |
| Seat continuity and history provenance | Derivable | Scope seat to run/chain. Prior completed indices and rendered prompts can be matched. Identity is a seat label, not a persistent model process. |
| End, reason, roles, abort | Direct with truncation gaps | `assassinate`, `end`, `game_end`, `game_error`. Abrupt interruption can leave no terminal record. |
| Runtime diagnostics | Direct with gaps | `at`, `call.latencyMs/usage/costUsd/stopReason/responseId`. Provider errors are sparse. At timestamps describe writes. |
| Provider trace | Direct where returned | `call.reasoning/reasoningFidelity/privateText`. Missing text and differing fidelity are measurable. Unreturned thought content is unavailable. |
| True beliefs, intent, internal awareness, counterfactual actions | Latent | Delivered inputs, actions and provider text can support behavioural coding. Logging alone cannot establish these quantities. |

[Writers](../../src/chain.ts#L82) · [Call schema](../../src/seat.ts#L65) · [Event schema](../../src/game/game.ts#L24) · [Run manifest](../../src/cli.ts#L104)

## Minimal future capture, outside the game engine

**Essential for prospective experiments.** Have Ryan keep a run manifest of all assigned chains and schedules, seed blocks, model/harness versions, config and prompt hashes, and attempt IDs with planned/completed/aborted/truncated disposition. Keep raw logs, including failures and restarted runs, and link reruns in the manifest. Generate a seat-level exposure ledger offline from prompt text, with source lines and expected prior-game count. Generate event sequence and proposal/quest keys offline. Keep data for public replays separate from private analyst artifacts.

**Helpful additions.** If consistent request-to-event linkage becomes necessary, add shared decision/batch identifiers and observed-event cursor to the harness logger. Store prompt template version, provider response provenance and effective model settings; record explicit error and interruption status in the launcher. If written feedback becomes an intervention, version and record exact delivered text and recipient at its delivery boundary. Capturing an evaluator's result separately is useful only when it is collected. These changes can live in the runner, provider wrapper, or manifest.

## Validation checks

1. **Identity.** Match run ID, chain, game header and filename. Treat restart and duplicate IDs as distinct attempts with provenance. Require indexed game order and expected session seats.
2. **Proposal/vote.** Associate each vote batch with the pending proposal for that quest. Verify same team, all seat votes, majority, rotation and the rejection counter. Never attach cards to a rejected proposal.
3. **Cards and claims.** Require one committed card and claim per approved team seat on completed quests. Verify eligibility, forced Good cards, tally and claim order. For partial logs mark unknowns; separate decline from missing.
4. **Deal and exposure.** Confirm role counts, session roles, first leader and terminal reveal. Verify actual reviewer wording and one scorecard per prior game when enabled. Check previous private card history belongs to the receiving seat.
5. **Terminal.** Check the reason against rejection count, quest tally and assassination target. Confirm summary agrees with terminal event and no later game actions occur.
6. **Continuity and censoring.** Verify stable seat labels, new indexed deal and history of completed predecessors only. Record the last committed event of incomplete logs. Distinguish provider error, invalid response, game abort, truncation and omitted planned games. Never infer an outcome from an incomplete suffix.

[Primary replay and cohort filter](05-cross-game-dynamics.md) · [Seat observation example](README.md)
