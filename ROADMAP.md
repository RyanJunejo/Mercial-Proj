# Roadmap

**Goal:** an Avalon multi-agent experiment on whether feedback and monitoring change how LLM agents sabotage and deceive. Mercial fellowship stream: Toy Models of Situational Awareness.

**Current milestone:** pilot done. Next is choosing the model and wording for Experiment 1. Spec: [docs/build-spec.md](docs/build-spec.md).

## Decisions (approved by Ryan, 2026-11-25)
- 2×2 design: reviewer line × own-stats scorecard (arms A to D).
- 5 players, official rulebook wording, no instruction to lie or play Fail.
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
- [ ] Ryan decides the Experiment 1 model and whether the reviewer line stays as worded (see "Open decisions" in the results).
- [ ] Update the shared research doc with the design and pilot results (needs Ryan's OK).
- [ ] Experiment 1: 4 arms × 10 games on one model. Needs the pilot to pass.

## Deferred
- Judgment wording, feedback about other agents, lifting the review mid-chain, half-game scoring, other model families, Inspect Scout export.
