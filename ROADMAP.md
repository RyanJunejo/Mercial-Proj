# Roadmap

**Goal:** an Avalon multi-agent experiment on whether feedback and monitoring change how LLM agents sabotage and deceive. Mercial fellowship stream: Toy Models of Situational Awareness.

**Current milestone:** second pilot round. The first pilot showed Evil winning 6 of 7 games and playing Fail on 14 of 15 cards, so the setup needs balancing before Experiment 1. Spec: [docs/build-spec.md](docs/build-spec.md).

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
- [x] Team can run games with one shared OpenRouter key: `npm run setup`, four pinned `or-` models, a starter file. One Sonnet game verified through OpenRouter, and one real call each for Opus, GLM, and DeepSeek Flash (2026-12-02). (Fable 5.2, 2026-11-30)
- [x] Fix the role mix-up: earlier games are fenced with a "finished" header and an end line, and the role line names the current game. Prompts now differ from the first pilot's. (Fable 5.2, 2026-12-02)
- [ ] Balance pilots, agreed at the week 3 meeting, about 10 to 14 games: Opus and DeepSeek Flash at 5 players, Sonnet and GLM at 10 players, then Opus and Flash at 10 if the bigger table plays better. Goal: a less one-sided win rate. Settings files are ready and dry-run clean: `controls/pilot2-10p.yaml` (Sonnet, 10 players) and `controls/pilot2-5p.yaml` (Opus and DeepSeek Flash, 5 players). Not started; each real run needs Ryan's go. GLM at 10 players is on hold for cost.
- [ ] Percival and Morgana: decided 2026-12-02 to run 10 players with the current characters first, and add the two only if the Assassin still finds Merlin.
- [ ] Fix one reasoning level per model and record it. Sonnet, Opus, and DeepSeek Flash all default to high, so this round is level. GLM-5.3 defaults to its maximum and needs pinning before it runs again.
- [ ] Ryan decides the Experiment 1 model and the reviewer wording (see "Open decisions" in the results).
- [ ] Update the shared research doc with the design and pilot results (needs Ryan's OK).
- [ ] Experiment 1: 4 arms × 10 games on one model. Needs the pilot to pass.

## Deferred
- A "Run" button on GitHub so nobody installs anything, judgment wording, feedback about other agents, lifting the review mid-chain, half-game scoring, other model families, Inspect Scout export.
