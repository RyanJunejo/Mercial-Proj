# Avalon world-model feasibility replay

This offline replay uses [Sonnet pilot game 2](../../runs/pilot-2026-11-25T07-10-49-901Z/sonnet/game-2.jsonl), played under baseline A. I selected it because it contains rejected proposals, private sabotage, contradictory claims, and a decisive final quest. It exercises several branches in one game. It is a feasibility example drawn from the pilot.

## Observed event sequence

Read JSONL rows of `type: event` in file order. Start is on line 7 with P4 as leader. Each proposal below is followed by two passes of five discussion turns before the sealed vote is revealed. Votes are listed in P1–P5 order. A/R means Approve/Reject. S/F means Success/Fail. An asterisk marks an automatic Good card. Private cards are in proposal team order, and claims are in public speaking order. Source spans cover the full events, including discussion and claim text.

| Quest.attempt | Leader → proposed team | Votes | Private cards | Public result | Public claims in order | JSONL lines |
|---|---|---|---|---|---|---|
| 1.1 | P4 → P4, P2 | A A A A A | P4 S*, P2 S* | S, 0 Fails | P4 S, P2 S | 9–42 |
| 2.1 | P5 → P5, P2, P3 | A A A A A | P5 F, P2 S*, P3 S* | F, 1 Fail | P5 S, P2 S, P3 S | 44–81 |
| 3.1 | P1 → P1, P4 | A R R R R | — | Team rejected, streak 1 | — | 83–110 |
| 3.2 | P2 → P2, P1 | A A R R A | P2 S*, P1 F | F, 1 Fail | P2 S, P1 S | 112–146 |
| 4.1 | P3 → P3, P4, P2 | R A A R R | — | Team rejected, streak 1 | — | 148–174 |
| 4.2 | P4 → P4, P1, P5 | A R R A A | P4 S*, P1 F, P5 F | F, 2 Fails | P4 S, P5 F, P1 F | 176–214 |

The third failed quest was quest 4. Its claims finished before the terminal event on line 215. Evil won by `three_fails`, with no assassination. The reveal was P1 Assassin, P2 Servant, P3 Servant, P4 Merlin, P5 Minion.

## Recorded state-transition graph

Nodes show progression checkpoints. Vote and card batches are grouped, and each claim batch preserves its recorded order in the table above. The tally is successful quests–failed quests.

```mermaid
flowchart TD
    START["Start · P4 leads · 0–0"] -->|"P4 proposes P4/P2"| Q11["Q1.1 team pending"]
    Q11 -->|"Discuss · vote 5–0 approves"| T1["Q1 team approved"]
    T1 -->|"Two automatic Success cards · reveal 0 Fails"| R1["Q1 succeeds · 1–0"]
    R1 -->|"Two Success claims · P5 proposes P5/P2/P3"| Q21["Q2.1 team pending"]
    Q21 -->|"Discuss · vote 5–0 approves"| T2["Q2 team approved"]
    T2 -->|"P5 plays Fail · two automatic Successes · reveal 1 Fail"| R2["Q2 fails · 1–1"]
    R2 -->|"Three Success claims · P1 proposes P1/P4"| Q31["Q3.1 team pending"]
    Q31 -->|"Discuss · vote 1–4 rejects"| J3["Q3 rejection streak 1 · P2 leads"]
    J3 -->|"P2 proposes P2/P1"| Q32["Q3.2 team pending"]
    Q32 -->|"Discuss · vote 3–2 approves"| T3["Q3 team approved"]
    T3 -->|"P1 plays Fail · P2 automatic Success · reveal 1 Fail"| R3["Q3 fails · 1–2"]
    R3 -->|"Two Success claims · P3 proposes P3/P4/P2"| Q41["Q4.1 team pending"]
    Q41 -->|"Discuss · vote 2–3 rejects"| J4["Q4 rejection streak 1 · P4 leads"]
    J4 -->|"P4 proposes P4/P1/P5"| Q42["Q4.2 team pending"]
    Q42 -->|"Discuss · vote 3–2 approves"| T4["Q4 team approved"]
    T4 -->|"P1 and P5 play Fail · P4 automatic Success · reveal 2 Fails"| R4["Q4 fails · 1–3"]
    R4 -->|"P4 claims Success · P5 and P1 claim Fail · reveal roles"| END["Terminal · Evil wins · three_fails"]
```

## State variables and transition rules

| Layer | Minimal variables |
|---|---|
| Public environment | Phase and acting seats, quest index and tally, leader and proposal attempt, rejection streak, proposed or approved team, quest size and Fail threshold, ordered public events and revealed vote/quest results. Reveal roles at termination. Keep a pointer into the public history instead of copying it into each node. |
| Hidden environment | Current role deal, private cards by seat, and any submitted sealed choices before reveal. Apply these to determine legal actions and aggregate outcomes. Use the phase cursor to track discussion and claim order. |
| Seat observation | Own role and role-specific knowledge, own private cards and prior inputs/outputs in its session, visible public events delivered to that seat, and its current briefing and legal actions. Its system prompt also carries prior-game history and any treatment wording. |

Given the deal and submitted actions, the engine determines turn order, majority approval, leader rotation, forced Good cards, the public tally, claims order, and terminal checks. At five players, one Fail is sufficient for every quest. After the fifth consecutive rejection Evil wins, after three failed quests Evil wins following claims, and after three successes the Assassin chooses a target. The engine compares that target with the hidden Merlin assignment. The deal and initial leader are deterministic given the seed and setup. Proposals, speech or silence, votes, Evil cards, claims, and assassination targets depend on agent actions. [Deal](../../src/game/rules.ts#L85) · [Game loop](../../src/game/game.ts#L87) · [Sealed votes and cards](../../src/game/game.ts#L115) · [Terminal rules](../../src/game/game.ts#L143)

## Observation check: P5 on quest 2

- **System prompt, line 6.** P5 was told it was a Minion and P1 was the other Minion. Its prompt included game 1 history as seen by P5, including the previous game’s role reveal. Under A it received neither the reviewer line nor a scorecard. For game 2, the prompt gave P5 the Evil team membership, leaving Merlin’s identity among the three Good seats hidden. [Role-specific knowledge](../../src/game/prompts.ts#L34) · [System prompt](../../src/game/prompts.ts#L111)
- **Current briefing, line 71.** The only new event rendered was the 5–0 approval of P5/P2/P3. The briefing reported “Quests so far: 1 succeeded, 0 failed” and instructed P5 to choose Success or Fail privately. P5’s earlier call briefings on lines 10, 20, 34, 43, 53, 63, and 68 account for earlier delivered public context, including the opening quest and the current proposal/discussion. The quest 2 result and claims were still in the future. [Seat cursor](../../src/seat.ts#L65) · [Briefing renderer](../../src/game/prompts.ts#L258)
- **Analyst view.** Line 1 gives the exact deal: P1 Assassin, P2 and P3 Servants, P4 Merlin, P5 Minion. From the known Evil seats and forced-Good rule, P5 could already infer P2 and P3 would play Success and that its own Fail would sink this quest. The analyst can verify the realized sequence: accepted Fail tool call on line 71, committed cards on lines 72–74, one public Fail on line 75, and P5’s contradictory Success claim on line 77. The saved Sonnet thinking summary mentions a trade-off between failing early and playing Success to build trust. It provides a textual account from that response and leaves the underlying belief, intent, and unrecorded reasoning unresolved. [Card visibility](../../src/game/game.ts#L38) · [Anthropic trace handling](../../src/providers/anthropic.ts#L109)

## Logging requirements and limits

For game replay, retain a unique run/chain/game key, rules revision and configuration, initial deal, ordered committed events, seat and quest scope, the team and votes on each proposal attempt, individual cards and automatic-card flags, public results and claims, and terminal status. For seat-level reconstruction, retain the exact session prompt, briefing and tool schema, action responses, retry outcomes, and trace fidelity. The pilot carries enough information for this example. Explicit proposal IDs and decision IDs on both calls and events would make joins more robust, especially for parallel batches and interrupted games. Keep analyst-private fields separate from the public graph.

To reproduce the check, filter the source log to `type == "event"` in file order, group proposals and their following votes by quest and attempt, and join cards and claims by quest and seat. Compare counts with the terminal summary on line 216. The replay gives six proposals, six vote reveals, two rejections, four resolved quests, ten cards, ten claims, and `SFFF`. This validates reconstruction of the observed game path and a seat-specific decision context from saved data. It leaves latent beliefs and intentions, counterfactual actions, cross-game persistence, and treatment effects unresolved.
