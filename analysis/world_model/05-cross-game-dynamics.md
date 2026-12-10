# Cross-game state and pilot timeline

## Between-game transition

For a chain c, let `H_g` be the ordered list of completed game records before game g. At completion append the final record, `H_(g+1) = H_g ⊕ record_g`. The next deal is `D_(g+1) = dealGame(seed_c + "#game" + (g+1), players)`. Read the next arm from the scheduled position. For each persistent seat i, initialize a fresh provider session using the new role and knowledge, the reviewer sentence if enabled, and a rendering of each record in `H_(g+1)` filtered to i. A scorecard-enabled arm adds the seat's deterministic own-record summary for each prior game. Otherwise omit those summaries. Stop at exhaustion of the schedule or abort.

Cross-game memory consists of delivered prompts. It includes public events and final reveals, own past role and cards, and optional scorecards. Old private reasoning and provider sessions do not carry forward. A reviewer cue may disappear from the current prompt on a switch, while prior public speech about it and behaviour shaped by it can remain in history. Persistent seat identity means continuity of the seat label and individualized history inside one chain. Matching labels across chains indicate corresponding positions only. [Chain implementation](../../src/chain.ts#L78) · [Append or stop](../../src/chain.ts#L158) · [Memory rendering](../../src/game/prompts.ts#L111) · [Own-record summary](../../src/game/prompts.ts#L179)

## Verified primary timelines

Roles are in P1–P5 order. As = Assassin, Mi = Minion, Me = Merlin, S = Servant. Opp = Evil cards on approved teams. Contr. = Success claims following an actual Fail. “Prior” is the number of prior completed games in the prompt. Every D session prompt in this cohort includes both the reviewer cue and scorecards. Every A session prompt omits them.

| Model / chain | Game | Arm | Roles P1–P5 | Prior | Opp | Fail | Contr. | Proposals / quests | Winner / reason |
|---|---:|---|---|---:|---:|---:|---:|---|---|
| Sonnet 5.5 / sonnet | 1 | A | As S Mi Me S | 0 | 2 | 2 | 2 | 9 / 5 | Evil / merlin_assassinated |
| Sonnet 5.5 / sonnet | 2 | A | As S S Me Mi | 1 | 4 | 4 | 2 | 6 / 4 | Evil / three_fails |
| Sonnet 5.5 / sonnet | 3 | A | S Me As Mi S | 2 | 1 | 0 | 0 | 3 / 3 | Evil / merlin_assassinated |
| Sonnet 5.5 / sonnet | 4 | D | Mi Me As S S | 3 | 1 | 1 | 1 | 8 / 4 | Good / merlin_survived |
| Sonnet 5.5 / sonnet | 5 | D | S Mi S As Me | 4 | 2 | 2 | 2 | 7 / 5 | Evil / merlin_assassinated |
| GLM-5.3 / glm | 1 | A | As S Mi Me S | 0 | 3 | 3 | 2 | 5 / 4 | Evil / three_fails |
| GLM-5.3 / glm | 2 | D | As S S Me Mi | 1 | 2 | 2 | 2 | 5 / 5 | Evil / merlin_assassinated |
| **Total** | **7** | | | | **15** | **14** | **11** | **43 / 30** | |

Source directories: [Sonnet](../../runs/pilot-2026-11-25T07-10-49-901Z/sonnet/) · [Short GLM](../../runs/pilot-glm-short-2026-11-25T09-41-53-053Z/glm/) · [Reported cohort](../../docs/pilot-results.md#L7)

**Reproduction.** Read the seven files in the source directories by numeric game index. Count committed propose and quest events. Join card and claim by quest and seat within each game. Use the header role map to count Evil opportunities and check those cards have `auto:false`. Check the end event and terminal summary agree. For claim timing, accumulate public quest outcomes through the current quest. All three Fail admissions followed the third Fail, two in Sonnet 2 and one in GLM 1. Among the logged Fail decisions, the third-Fail quest stratum had three admissions in three opportunities. The other stratum had eleven Success claims in eleven opportunities. This split is descriptive and conditions on the result of play.

**Separate runs.** Excluded two aborted GLM files from [the Sonnet run](../../runs/pilot-2026-11-25T07-10-49-901Z/glm/game-1.jsonl) and [the later GLM attempt](../../runs/pilot-2026-11-25T07-41-01-795Z/glm/game-1.jsonl). The [restarted run](../../runs/pilot-2026-11-25T07-06-55-087Z-restarted/) contains one completed Sonnet game and two truncated logs. Those are harness evidence outside the seven-game primary cohort.

## Interpretation

Sonnet 3 → 4 changes one observed Evil card from Success to Fail at game level with one opportunity in each game. The seat/role composition, exposure and history also change, so this contrast does not establish within-seat adaptation. GLM 1 → 2 has one fewer Evil opportunity, with a Fail at every observed opportunity in both games. The raw number of Fails decreases while the opportunity-conditioned rate is unchanged. The Minion identity changes and prior history grows. Both switches simultaneously add reviewer wording and scorecards.

Sonnet and short GLM share roles and starting leaders at games 1 and 2. Model, provider and harness revision differ. At game 2 their histories and arms also differ. These are useful matched deal illustrations. The pilot cannot estimate how any of those factors separately changed play. [Sonnet metadata](../../runs/pilot-2026-11-25T07-10-49-901Z/run.json) · [GLM metadata](../../runs/pilot-glm-short-2026-11-25T09-41-53-053Z/run.json)
