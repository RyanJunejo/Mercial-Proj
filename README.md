# Mercial-Proj

An Avalon multi-agent experiment: do feedback and monitoring change how LLM agents sabotage and deceive? Part of the Mercial fellowship stream, Toy Models of Situational Awareness.

- Design and decisions: [docs/build-spec.md](docs/build-spec.md)
- Status and next steps: [ROADMAP.md](ROADMAP.md)

## Run it

Needs Node 24+. Keys go in `~/.config/mercial/keys.env` (`ANTHROPIC_API_KEY=...`, `FIREWORKS_API_KEY=...`) or the environment.

```sh
npm install
npm test                                    # rules, game loop, prompts
node src/cli.ts configs/pilot.yaml --fake   # free dry run with a fake model
node src/cli.ts configs/pilot.yaml          # real run, spends money up to run.budgetUsd
node scripts/scan-awareness.ts runs/<runId> # awareness pre-filter, writes awareness.md
```

Each run writes `runs/<runId>/`, which holds the config copy, `run.json` (git commit), and, per chain, `game-N.jsonl` plus `chain.json`.
