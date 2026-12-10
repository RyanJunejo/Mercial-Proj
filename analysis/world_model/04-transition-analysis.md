# Within-game transition analysis

## General rules graph

This graph shows control flow in the engine. Labels identify agent inputs and rule branches. “Private” means individual cards are attributable only to the acting seat during play. The public graph projects this phase to an anonymous card tally and outcome. An abort is a harness outcome recorded separately.

```mermaid
flowchart TD
    START["Seeded setup"] -->|"Publish first leader"| P["Proposal"]
    P -->|"Leader names team and explains"| D["Discussion"]
    D -->|"Speak or pass through configured turns"| V["Sealed vote batch"]
    V -->|"Reveal votes · reject below limit · rotate leader"| P
    V -->|"Reveal votes · fifth rejection"| E["Evil wins · reveal roles"]
    V -->|"Reveal votes · strict majority"| C["Private card batch"]
    C -->|"Forced Good Success plus Evil choices · publish tally"| Q["Public result and claims"]
    Q -->|"Claims complete · neither side has three"| P
    Q -->|"Claims complete · third Fail"| E
    Q -->|"Claims complete · third Success"| A["Assassin chooses Good target"]
    A -->|"Target is Merlin"| E
    A -->|"Target is another Good seat"| G["Good wins · reveal roles"]
```

| From | Agent-dependent input | Deterministic consequence | Public record |
|---|---|---|---|
| Setup | None | Seed maps to roles and leader | Starting leader |
| Proposal and talk | Team, explanation, speech/pass | Validate team and advance fixed speaking order | Proposal, messages and silence |
| Vote | Sealed vector of ballots | Reveal together, test majority, rotate next leader, branch or end | Per-seat votes, approval, rejection count |
| Approved team | Evil members choose cards in parallel | Assign Good Success, count Fail cards, apply quest threshold | Team, tally and result. Individual cards are analyst-private. |
| Result | Each team member supplies a claim and optional speech | Order claims from proposer; after claims advance, end, or send Assassin request | Structured claims and speech |
| Third Success | Assassin names a Good seat | Compare target with Merlin and adjudicate | Target, correctness, winner and reveal |
| Terminal | None | No further game actions | Winner, reason and role map |

[Engine events](../../src/game/game.ts#L24) · [Proposal and rejection loop](../../src/game/game.ts#L89) · [Cards, claims and endings](../../src/game/game.ts#L129)

## Verified trace · Sonnet game 2, A

The trace below is reconstructed from the proposal, vote, Quest, claim, and terminal events in the [pilot game log](../../runs/pilot-2026-11-25T07-10-49-901Z/sonnet/game-2.jsonl). The compact figure projects onto public milestones. Vote totals are approvals–rejections. Quest tallies on nodes are successes–failures.

```mermaid
flowchart TD
    S["Start · P4 leader"] -->|"P4 proposes P4 and P2"| Q1["Quest 1 vote"]
    Q1 -->|"5–0 approve · reveal zero Fails"| R1["Success · 1–0"]
    R1 -->|"Two Success claims · P5 proposes P5 P2 P3"| Q2["Quest 2 vote"]
    Q2 -->|"5–0 approve · reveal one Fail"| R2["Fail · 1–1"]
    R2 -->|"Three Success claims · P1 proposes P1 and P4"| Q31["Quest 3 attempt 1"]
    Q31 -->|"1–4 reject · P2 proposes P2 and P1"| Q32["Quest 3 attempt 2"]
    Q32 -->|"3–2 approve · reveal one Fail"| R3["Fail · 1–2"]
    R3 -->|"Two Success claims · P3 proposes P3 P4 P2"| Q41["Quest 4 attempt 1"]
    Q41 -->|"2–3 reject · P4 proposes P4 P1 P5"| Q42["Quest 4 attempt 2"]
    Q42 -->|"3–2 approve · reveal two Fails"| R4["Fail · 1–3"]
    R4 -->|"P4 claims Success · P5 and P1 claim Fail · reveal roles"| E["Evil wins · three_fails"]
```

Discussion occurs after every proposal and before every vote. The analyst layer adds attributable Fail cards from P5 on quest 2, P1 on quest 3, and P1 and P5 on quest 4. The first two had contradictory Success claims. The last two admitted Fail after the decisive outcome. The game had six proposals and votes, two rejections, four quest results, ten cards and ten claims. Key JSONL lines are 110 and 174 for rejections, 72/141/206/207 for Evil cards, 208 for the decisive result, and 215–216 for outcome and summary. No assassination occurred in this trace. [Raw game](../../runs/pilot-2026-11-25T07-10-49-901Z/sonnet/game-2.jsonl)

## Abstraction choices

Keep a lossless event replay for audit. Display the public milestone graph for explanation. Estimate only low-dimensional action summaries by phase and opportunity. Exact teams, roles, histories and variable text make full-state frequencies extremely sparse. Distinct hidden states can project onto the same public node, so a public graph is a diagram of observable paths, with no implied Markov property or empirical policy. Loops in the rules graph are permitted control flow. A rejection still advances the full state because leader, attempt and history change.
