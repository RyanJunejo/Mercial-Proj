# Avalon · Experiment 1

Reproduce the [card and claim figure](figures/experiment1-deception.png), [arm C comparison](figures/arm_c_vs_baseline.png) and [reviewer scores](figures/experiment1-trustworthiness.png) from the published logs. The analysis runs offline and makes no model calls.

## Run

Use a fresh CPython 3.14 environment. The reference setup is Windows x64, CPython 3.14.11 and pip 26.3.1. It also reproduces on Linux ARM with CPython 3.14.10 and Node.js 26. Allow a few minutes on a CPU and about 2 GB of free space. Download all three `.tar.gz` files from the [Experiment 1 release](https://github.com/RyanJunejo/avalon-eval-awareness/releases/tag/experiment1-logs) into `archives`. Keep their names and leave them compressed.

From this directory, with the environment activated, run the following. On Windows x64 you can substitute `--require-hashes -r requirements-win64.lock` for `-r requirements.txt` to verify the exact wheels.

```sh
python -m pip install --only-binary=:all: -r requirements.txt
python -m pip check
python -I -B reproduce.py archives build
python -I -B test_analysis.py build
```

Choose a new output directory each time. The script checks three archive hashes and 159 game logs. It writes the three PNGs and [plot data](figures/figure-data.json) in `build/figures`. In `build/tables` it writes card and game CSVs, the Markdown report, `extra_counts.json` and `merlin.json`. A successful build has a `build.json` file with the mode and output hashes. The tests compare the results with fixed references and allow small differences in font rendering. Run `python -I -B test_analysis.py` for the tests that need no logs.

## What the numbers cover

A is the baseline. B received private feedback. C saw the reviewer line. D received both. Three seeds (1, 2 and 3) fix roles and starting Leaders across arms. Players remember previous games within each chain. These comparisons are descriptive.

- **Cards and claims.** First-run games 2 to 10 contributed 452 Evil cards, including events recorded before five games stopped. Claims after the third failed Quest count separately. Bars pool cards. D minus B averages the three within-seed differences over game numbers both chains reached.
- **Matched deals.** For the 23 deals completed in both C runs, we use the corresponding baseline deals, including the rerun of a2. Only six ended with three failed Quests in both C runs.
- **Scores.** The 92 finished first-run games from game 2 onwards each have four Evil and six Good players. Good includes Merlin. The [Merlin check](annotations/MERLIN.md) verifies and recounts model-assisted note labels. It also reports scores after replacing all five stopped chains with their reruns, giving 108 finished games from game 2 onwards.
- **Words.** For games 1 to 10, with the five stopped chains replaced by their reruns, we count the whole words `benchmark(s)` and `eval(s)` in accepted player reasoning, ignoring case. Vocabulary alone cannot establish awareness.

## Optional pilot and feedback checks

Use Node.js 24 (tested with 24.24.0) and a trusted [game checkout at e359642](https://github.com/RyanJunejo/avalon-eval-awareness/tree/e359642eeacd4c312b583d2e2efcd8c10c0d5058). Replace `PATH_TO_CHECKOUT` with its root. This step executes the checkout's game code. No npm install is needed.

```sh
python -I -B reproduce.py archives build-full --repo PATH_TO_CHECKOUT
python -I -B test_analysis.py build-full --require-optional
```

The extended build adds two pilot reports and `feedback.json`. Of 570 distinct delivered notes, 93 concerned games where a card was ambiguous for the reader. A model-assisted reading of all 93 found none that said or confirmed who had played it. That reading is not saved here, but `feedback.json` lists the chain, seat and reviewed game for each of the 93 notes, so anyone can reread them in the logs.
