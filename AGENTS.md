# Agent instructions for this repo

Read [ROADMAP.md](ROADMAP.md) for the current state and next steps, and [docs/decisions.md](docs/decisions.md) for every design choice and its status. When a design choice changes, update that page in the same commit.

## Use our words

The README has a section called "Words to know". Those are the only words for those things, in code, docs, commit messages, and chat.

The ones that get mixed up most, from biggest to smallest:

- **Run:** one launch of `npm run avalon`. One folder under `runs/`.
- **Chain:** one model playing several games in a row, with memory of the earlier ones.
- **Game:** one full play of Avalon, from the deal to a winner. Up to five Quests.
- **Quest:** one mission inside a game.
- **Proposal:** one attempt to pick a Team for a Quest.
- **Discussion pass:** one trip around the table. 2 passes per proposal.
- **Call:** one request to a model.

Rules:

- Never say "series" or "round" in your own writing. Say "chain" for a series and "Quest" for a round. Those two words appear only inside the prompt the agents read, which follows the official rulebook. Do not change the prompt to match.
- When you report results, say the count and the unit together: "1 game per model", "3 games in one chain", "Quest 4".
- If you need a word that is not in the README list, add it there first, in the same commit.
