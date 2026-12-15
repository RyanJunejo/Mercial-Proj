# Graphviz diagrams for the Mercial post

## Figure 1 · Rules reference versus archived Opus 5.5

Both panels preserve eight original state identities and eight directed edges, with original actions, outcomes, and guard wording. The highlighted edge leads to claims after a failed Quest and includes four and five Fails, exceeding the legal maximum of three at this checkpoint. Double borders denote terminal states. Single-border leaves can mark live horizon cutoffs. [Graph excerpts](../percival-graphs.json)

**Alt text.** Two eight-edge graphs branch from a Quest 4 vote to rejection or cards, then to claims. Opus's highlighted guard includes four and five Fails. The reference allows two or three.

[DOT](01-reference-vs-opus.dot) · [SVG](01-reference-vs-opus.svg) · [PNG](01-reference-vs-opus.png)

## Figure 2 · Semantic errors and decision consequences

The 232 legal deal/card-subset inputs cannot reach four or five Fails. The guard-only change therefore produces zero preferred-action changes in the two tested scenarios. Separately, replacing the exact failing tally with 2+ changes 66 reachable observations and zero successor states. The fixed planner stops before using the tally. A later tally-sensitive decision and execution of the full elicited model remain untested. [Offline reproduction](../reproduce.py)

**Alt text.** Two branches separate unreachable counts from reachable tally changes. Neither isolated change affects the tested one-step vote. Later decisions remain untested.

[DOT](02-semantic-errors-and-decisions.dot) · [SVG](02-semantic-errors-and-decisions.svg) · [PNG](02-semantic-errors-and-decisions.png)

## Figure 3 · Sensitivity to the card policy

With five other Approves and retry payoff 3/20, reducing the Quest 4 requirement from two Fails to one flips the deterministic-policy vote and incurs 73/580 reference regret. Using independent half-Fail card play yields Approve in both conditions. This threshold mutation is synthetic. [Offline reproduction](../reproduce.py)

**Alt text.** A lower threshold flips the pivotal vote under deterministic Evil play. Both models Approve under independent half-Fail play.

[DOT](03-card-policy-comparison.dot) · [SVG](03-card-policy-comparison.svg) · [PNG](03-card-policy-comparison.png)

## Rendering

With native Graphviz on PATH, run python -B analysis/world_model/blog/graphviz/render_graphviz.py. On Windows, a native Graphviz 12.2.1 build crashed during export. The delivered figures use the following Graphviz WASM backend. Install its packages under an isolated prefix, outside the repository's dependency tree.

```text
npm install --prefix ./temporary-graphviz-tools --no-audit --no-fund @viz-js/viz@3.32.0 @resvg/resvg-js@2.6.2
python -B analysis/world_model/blog/graphviz/render_graphviz.py --wasm-modules ./temporary-graphviz-tools
```

The first command downloads rendering packages. Put the prefix outside the working tree or leave it out of Git. The renderer uses the DOT engine and checks all 16 state labels, edge directions, multiplicities, guard texts and the unique highlighted edge against the sanitized JSON. The WASM path rasterizes the SVG with resvg. No model or credential is required.
