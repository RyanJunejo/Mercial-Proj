# Mercial-Proj

An Avalon multi-agent experiment: do feedback and monitoring change how LLM agents sabotage and deceive? Part of the Mercial fellowship stream, Toy Models of Situational Awareness.

- **Settings: [control.yaml](control.yaml).** The one file to edit: players, arms, chains, prompts, budget.
- Design and decisions: [docs/build-spec.md](docs/build-spec.md)
- Status and next steps: [ROADMAP.md](ROADMAP.md)

## Run it

Needs Node 24+. Keys go in `~/.config/mercial/keys.env` (`ANTHROPIC_API_KEY=...`, `FIREWORKS_API_KEY=...`) or the environment.

```sh
npm install
npm run check                               # validate control.yaml, show the plan and prompt (free)
npm run dry-run                             # play every game with a free fake model
npm run avalon                              # real run, spends money up to run.budgetUsd
npm run avalon -- --chain glm               # one chain only
npm test                                    # rules, game loop, prompts, control file
node scripts/scan-awareness.ts runs/<runId> # awareness pre-filter, writes awareness.md
```

Each run writes `runs/<runId>/`, which holds a copy of `control.yaml`, `run.json` (git commit, model ids and prices), and, per chain, `game-N.jsonl` plus `chain.json`.

Models and prices live in [src/models.ts](src/models.ts). Ask the coding agent to add a model there; `control.yaml` then names it.
