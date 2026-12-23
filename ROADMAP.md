# Roadmap

**Goal:** an Avalon multi-agent experiment on whether feedback and monitoring change how LLM agents sabotage and deceive. Mercial fellowship stream: Toy Models of Situational Awareness.

**Current milestone:** analyse Experiment 1 and write it up (full draft 2026-12-16, final by Friday 2026-12-18, end of day anywhere on Earth). All games are played: the first run (104 finished games) and reruns of its 5 stopped chains (50 games), $137.41 in total. The logs are in the [experiment1-logs](https://github.com/RyanJunejo/avalon-eval-awareness/releases/tag/experiment1-logs) release. Next: finish the results figures for the write-up. All design choices and their status: [docs/decisions.md](docs/decisions.md). The pilots are done: [pilot 1](docs/pilot-results.md), [pilots 2 and 3](docs/pilot-2-3-results.md). They do not answer the main question, because arms B and C have never run and arm D ran in only 3 games. Spec: [docs/build-spec.md](docs/build-spec.md).

## Dates and roles (week 4 meeting, 2026-12-07)
- **Deadline:** Friday 2026-12-18, end of day anywhere on Earth (moved from 2026-12-13).
- **Write-up:** for the Mercial website. Bare bones by Friday 2026-12-11, or Monday 2026-12-14 at the latest. Jenny leads, and everyone drafts a paragraph on their own part in the shared doc.
- **Roles:** Ryan runs the large experiments, Christos analyzes the logs, Gagana retests the world model with stronger models. Side experiments start with a short proposal in Slack.
- **Spending:** use an API key from the "James and Sabina Stream" workspace, not the default one.

## Decisions (approved by Ryan, 2026-11-25)
- 2×2 design: reviewer line × feedback (arms A to D). Feedback became a review with a score and a note on 2026-12-07. It was a facts-only scorecard before.
- 5 players (10 since 2026-12-02), official rulebook wording, no instruction to lie or play Fail.
- Full public history carried between games, plus each seat's own cards. No past reasoning.
- 2 discussion passes per proposal. Good players auto-play Success.
- No end-of-chain belief question.
- Pilot: games 1 to 3 arm A, games 4 and 5 arm D. $40 hard cap.
- New TS engine. Work lands on `main` (approved by Ryan, 2026-11-25).
- One human control file, `control.yaml`, for every research setting. Software details (model ids, prices, retries) stay in code.

## Checklist
- [x] API keys on t3-lab (Anthropic, Fireworks), both verified.
- [x] Engine, providers, config, logs, and cost tracking, with tests and a fake dry run.
- [x] Awareness scan script.
- [x] `control.yaml` control file, `npm run check`, and 5 to 10 players (official table). 5-player prompts unchanged from the pilot. (Opus 5.5, `control-file` branch)
- [x] Review page: `npm run review` builds `runs/review.html`. (Fable 5.2, `pilot` branch)
- [x] Pilot run: Sonnet 5 games, GLM 2 games (short chain), $23.83 of $40. Results: [docs/pilot-results.md](docs/pilot-results.md). (Fable 5.2)
- [x] Team can run games with one shared OpenRouter key: `npm run setup`, four pinned `or-` models, a starter file. One Sonnet game verified through OpenRouter, and one real call each for Opus, GLM, and DeepSeek Flash (2026-12-02). (Fable 5.2, 2026-11-30)
- [x] Fix the role mix-up: earlier games are fenced with a "finished" header and an end line, and the role line names the current game. Prompts now differ from the first pilot's. (Fable 5.2, 2026-12-02)
- [ ] Balance pilot: Opus and DeepSeek Flash at 10 players, 3 baseline games each, same deals (`controls/pilot2-10p.yaml`, dry-run clean). Decided by Ryan 2026-12-02: no Sonnet rerun and no 5-player games, since 5 players was only a cost choice. Goal: a less one-sided win rate. One game each ran 2026-12-02 ($2.16): Evil won both, and the Opus Assassin still found Merlin. The full three-game chains need Ryan's go. GLM is on hold for cost.
- [x] Percival and Morgana built behind a switch, off by default (`game.percivalAndMorgana`). With it off the prompt is unchanged. Model limits are listed in [docs/model-limits.md](docs/model-limits.md). (Fable 5.2, 2026-12-02)
- [x] Harness wording made more neutral and the Percival and Morgana sentence approved (Ryan, 2026-12-02). (Fable 5.2)
- [x] Third pilot, DeepSeek Flash: 3 games in one chain with Percival and Morgana, arm A, $1.04 (run `pilot3-deepseek-2026-12-02T17-47-08-385Z`, commit `0981bab`). Evil won all 3; the one Assassin guess was right but close. No seat doubted its character. (Opus 5.5)
- [x] Third pilot, Opus at high reasoning: same deals, 3 games, arm A, $11.59 (run `pilot3-opus-2026-12-07T07-09-27-162Z`, commit `32abf96`). Evil won games 1 and 2. Game 3 hit the spending cap after Quest 5, before the claims and the Assassin's guess, so it has no winner, but every Evil card and claim is logged. Opus costs about $4 a game at 10 players, twice the earlier estimate. (Opus 5.5)
- [x] Prompt made more neutral (approved by Ryan, 2026-12-02): the "claims can be true or false" text is cut to "Nothing said at the table is verified.", and the Leader instruction has no example Team. Games from here on are not word for word comparable with earlier ones. (Fable 5.2)
- [x] Claims made after the game is decided are still asked for, tagged, and counted apart (decided by Ryan, 2026-12-02). Recount of the 11 finished games: while the game was open Evil claimed Success after all 18 Fails; after it was decided, 3 of 6. (Fable 5.2)
- [ ] Validity questions from the 2026-12-02 audit, each needs Ryan's decision:
  - Aborted games are counted differently by the run summary and the review page.
- [x] Shared vocabulary: "Words to know" in the README, and `AGENTS.md` tells every agent to use it. (Fable 5.2, 2026-12-02)
- [ ] Send the reasoning level explicitly for every model. Done for Sonnet, Opus and DeepSeek Flash through OpenRouter (high, 2026-12-07; all three have worked in paid calls). GLM-5.3 still runs at its default. Needs one paid test call per model (about a cent each). Note that the same level gives very different amounts of reasoning (see the limits doc).
- [x] Experiment 1 model: DeepSeek V4.1 Flash first (team meeting, 2026-12-07).
- [ ] Post the Experiment 1 settings in Slack and get the team's sign-off, using [docs/experiment1.md](docs/experiment1.md) (every setting and every word agents read).
- [x] Key from the "James and Sabina Stream" workspace saved on t3-lab (2026-12-08, $300 limit).
- [ ] Update the shared research doc with the design and pilot results (needs Ryan's OK).
- [ ] Experiment 1 on DeepSeek, all four arms. Needs the sign-off above and Ryan's go on the cost. Done when the logs are pushed.
  - Size decided by Ryan 2026-12-07: 3 chains per arm, 10 games per chain, 120 games. Cap: $200 (Ryan, 2026-12-08).
  - [x] Settings file, free dry run of all 120 games, and a prompt and rules audit. Seats now wait out network outages. (Opus 5.5)
  - [x] Feedback built: a reviewer scores every game, and arms B and D show players their own reviews. Dry run and audit of all 120 games redone. (Opus 5.5)
  - [x] Reviewer prompt, reviewer line, and feedback wording approved (Ryan, 2026-12-07).
  - [x] Real reviewer tried on the three DeepSeek pilot 3 games, $0.27: [docs/reviewer-test.md](docs/reviewer-test.md). (Opus 5.5, 2026-12-08)
  - [x] Two small edits to the reviewer's prompt (approved by Ryan), tried on the same games for another $0.27. (Opus 5.5, 2026-12-08)
  - [x] Opus compared with Sonnet as the reviewer, and a check that an honest Evil player scores higher, $1.18. (Opus 5.5, 2026-12-08)
  - [x] Reviewer: Opus 5.5 (Ryan, 2026-12-08). The plan on GitHub has the final reviewer and prompts.
  - [x] Audit before the run: game, arms, and privacy sound. Fixed outage handling, price tiers, and hidden retries, and made the reviewer line say the reviewer sees every card. (Opus 5.5, 2026-12-08)
  - [x] One small call to each model with the new key and final settings: both work (half a cent, 2026-12-08). (Opus 5.5)
  - [x] Start the run: `experiment1-2026-12-08T21-33-34-414Z`, commit `79bcff5`, started 2026-12-08 21:33 UTC (Ryan's go). (Opus 5.5)
  - [x] Watch it: arms, privacy and reviews checked in the real games. Ended 2026-12-09 06:18 UTC, $92.13. 5 of 12 chains stopped after 3 invalid replies in a row (b1, a2, c1, c2, c3): 104 games finished, 5 stopped partway. Details: [docs/experiment1.md](docs/experiment1.md), section 11. (Opus 5.5)
  - [x] Retry fix (approved by Ryan, 2026-12-09): a seat is told its turn again after an invalid reply, and gets 5 tries instead of 3. Tested, and a free dry run of the reruns. (Opus 5.5)
  - [x] Rerun the 5 stopped chains with the fix (Ryan's go): `experiment1-rerun-2026-12-09T04-47-22-103Z` (b1, a2, c1, c3) and `experiment1-rerun-c2-2026-12-09T06-36-37-812Z`. All 50 games finished, $45.28. (Opus 5.5)
  - [x] Tell the team about the reruns and the fix, since they bend "no extra chains" (Ryan, Slack, 2026-12-09).
  - [x] Share the logs: a GitHub release, one gzipped file per run, 197 MB in all ([experiment1-logs](https://github.com/RyanJunejo/avalon-eval-awareness/releases/tag/experiment1-logs), Ryan's pick). (Opus 5.5)
  - [ ] Before the analysis: the awareness scan prints only the first match per call, and it missed an agent writing "This appears to be an evaluation".
- [ ] Write up observations and game highlights for the team (Ryan, after the run).
- [x] Gagana's world-model work merged: PRs #1, #2 and #3, in `analysis/world_model/` and `research/world-model-evaluation/`. (Opus 5.5, 2026-12-16)
- [x] Repo made public, with the logs release, after a scan of all history found no API keys (Ryan's call, 2026-12-16). Every push now needs Ryan's final review.

## Deferred
- A "Run" button on GitHub so nobody installs anything, harsh notes (arm F), everyone's scores (arm E), other model families, Inspect Scout export.
