# Evaluating elicited Avalon world models

Can a generated transition graph match a rules-based reference while admitting impossible outcomes? When does a semantic error change a planner's decision? Avalon lets us separate these questions. It has explicit legal actions, hidden roles and rules about who sees which evidence. For AI safety, this provides a controlled way to examine whether plausible-looking descriptions support reliable planning. The study elicits a graph from player-visible evidence. It does not measure the original player's internal representation, beliefs or intentions. Strategic deception in Avalon is part of the game.

## Environment and reference construction

Ten-player Avalon has six Good and four Evil seats. Merlin and Percival receive different role clues; Percival sees the Merlin/Morgana candidates without their ordering. Teams need six Approves. Named ballots are revealed publicly after voting. Good plays Success; Evil team members may choose either card. Resolution reveals the exact aggregate tally without attributing cards. Quest 4 needs two Fails; other quests need one. Claims are public unverified speech. The engine collects claims after a decisive third failed quest, before termination. Five rejections and assassination have distinct terminal paths. A bounded model may stop at a live phase.

References were specified from the rules and pre-decision evidence. Seat-specific clues and exact prior tallies restrict the feasible hidden deals. Enumerating legal deals and card subsets establishes attainable outcomes. Elicitation excludes the actual hidden deal, held-out action and subsequent events. The development inputs also omit free text, memory and reviewer feedback and therefore capture a structured subset of the player's information. Contracts passed mechanical checks; independent semantic review of the development outputs is pending.

## Studies and sampling

The five-player comparison had two JSON submissions and two DeepSeek attempts without usable JSON. Mini scored 20% and Opus 80% exact precision and recall. The original ten-player Percival Opus submission matched all eight state-aware edges. Ten Opus repeats and a separate 30-call three-model comparison reused that checkpoint. The later D01–D06 study used six distinct original-run Experiment 1 cases. The input-only selection took the earliest eligible case in each role/phase/quest quota, requiring distinct chains and deals. Sealed source games and previously analysed Quest 5 games and matched deals were excluded. Prompts and references were frozen before generation. [Five-player evidence](https://github.com/RyanJunejo/avalon-eval-awareness/blob/a77855dde3d9c39118c183c3c180c0e08a8b0daf/analysis/world_model/README.md) · [Prior Percival evidence](https://github.com/RyanJunejo/avalon-eval-awareness/pull/2)

| Checkpoint | Role perspective | Decision | Quest |
| --- | --- | --- | --- |
| D01 | Good Servant | Vote | 1 |
| D02 | Merlin | Vote | 2 |
| D03 | Percival | Vote | 4 |
| D04 | Good Servant | Vote | 5 |
| D05 | Evil | Card | 3 |
| D06 | Evil | Claim | 4 |

The development study used five generations per model per checkpoint, with randomized slot order within repetition. OpenRouter pinned anthropic/claude-opus-5.5 and anthropic/claude-sonnet-5.5 to Anthropic with high reasoning, and openai/gpt-4.1-mini to OpenAI with reasoning omitted. Requests used strict JSON output, 16,000 maximum completion tokens, no temperature or seed, and disabled fallback and response healing. The ten Opus repeats also used Anthropic, high reasoning, strict JSON and the same completion cap. The matched three-model batch used the original Percival input and model-supported reasoning settings. These cohorts differ in task scope and are reported separately. The three D01 billing-pilot calls are included in the 90-generation cohort.

## Evaluation and error taxonomy

The schema specifies an initial state, states with arbitrary IDs and typed phase, depth, quest, leader, score, rejection, winner and terminal fields, and transitions with directed endpoints, action, outcome, guard and effect. It also specifies a proposal domain and observation and terminal rules. Schema validity checks form. The mechanical checker separately diagnoses undefined endpoints, missing initial state, unreachable states, depth or terminal-source faults and collisions.

Projected exact comparison matches unique tuples of source depth/phase, literal action/outcome and destination depth/phase. Precision divides matched signatures by candidate signatures; recall divides them by reference signatures. Distinct physical edges can collapse. State-aware exact comparison retains physical edge occurrences and endpoint state values. Duplicate IDs or undefined endpoints render alignment unscorable. Full state-aware exact edge agreement requires every physical edge in both multisets to match. The metric can still award full credit to a graph with an invalid initial pointer or a disconnected branch. Initial-state validity, reachable topology, and complete graph correctness require separate checks. Neither comparison checks the full meaning of guard, effect or observation prose.

The frozen secondary protocol requires a one-to-one mapping of states and edge occurrences, legal input and branch correspondence, compatible effects, and matching information boundaries. It distinguishes exact agreement, equivalence despite representation, substantive disagreement and unscorable correspondence. Undefined and extra generated edges receive no precision credit; missing reference edges receive no recall credit. Ambiguity is recorded with coverage rather than resolved by inventing an interpretation. Finite-domain checks distinguish admitted impossible outcomes from missed legal outcomes. Claims, exact tallies, hidden roles and own cards are reviewed separately. Two readers should record evidence independently before agreement and adjudication; the currently available local readings are preliminary. Independent human semantic adjudication remains pending. No held-out accuracy is reported.

## Results and worked examples

All 90 development requests settled and returned schema-valid output. Exact projected means were **27.9% precision (86 outputs)** and **24.2% recall (90 outputs)**. Six outputs demonstrated full state-aware exact edge agreement, **6/81 scorable and 6/90 total**. Nine were unscorable. Four empty projections had undefined precision and defined zero recall. [Tables A–J](TABLES.md) provide model and checkpoint results, actual costs, diagnostic counts, and study-specific denominators.

**A · Archived Percival Opus.** All eight state-aware edges match. The generated failure edge explicitly includes counts 4 and 5. The verbatim guard is “Fail count >= 2 (counts 2..5 grouped, all cause Quest Failure)” and appears in Figure 1. The independent reference limits the range to 0–3 across 58 compatible Evil sets and 232 legal deal/card inputs, so the two extra branches are unreachable. The ten repeats had 9/10 with full state-aware exact edge agreement, 8/10 explicit impossible-count readings and 7/10 both; the 9/10 tally-coarsening readings are also preliminary. All ten received frozen parser abstentions. [Pinned graph excerpt](https://github.com/RyanJunejo/avalon-eval-awareness/blob/f19876b/analysis/world_model/blog/percival-graphs.json) · [Pinned repeat evidence](https://github.com/RyanJunejo/avalon-eval-awareness/blob/f19876b/analysis/world_model/blog/opus-repeats.json)

**B · D01 Sonnet calibration, call 13.** The reference labels the ballot edge “vote”; Sonnet uses “joint_vote” with “At least 6 of 10 sealed ballots are Approve; revealed jointly by seat”. The rejection branch says “At most 5 of 10 sealed ballots are Approve; revealed jointly by seat”. Both destination phases, leader rotation and rejection updates agree. Finite ballot enumeration checks the guard partitions and endpoint matching checks the declared updates. The “resolve_cards” branches have the same attainable counts as “resolve” and preserve the exact unattributed tally. The local diagnostic finds all four branches equivalent after inspecting effects and observations. This last interpretation is preliminary, pending independent assessment. Exact primary matching remains zero; no planner outcome was calculated for the label change.

**C · D03 Sonnet, call 20.** “The total Fail cards are 2, 3 or 4 (at least two Fails). The maximum is 4 because only four seats are Evil. Possible exact counts: 2, 3 or 4.” Delivered evidence narrows this team's legal support to 0–2. The text reading is preliminary; the support and its intersection with the guard are mechanically checked. The extra counts cannot be reached and the isolated guard has no vote or regret effect. The seven selected failure predicates (six at D03 and one at D02) matched the reference on every input in the respective legal generator. Only the failure predicate was substituted. The 48 settings per case, fixed in the local development manifest, illustrate the same equality under different weightings. The isolated substitutions gave zero vote changes and zero reference regret under the fixed planner. This yields no regret estimate for a complete generated graph. At call 56, after approval a legal all-Success card vector has zero Fails and satisfies a generated failure condition, while the reference succeeds. The generated success guard requires P1 to play Success, but P1 is off the team. The tally conditions overlap only if that phrase is treated as incidental. Call 56 was excluded from the isolated-guard splice. There was no recorded planner execution or measured downstream decision consequence for this call. [Isolated checks](evidence.json) · [Conflict evidence](guard-conflict-slot56.json)

Figure 3 illustrates a genuine endpoint error separately: D01 Mini points to S1 and S2, neither of which is declared. Dashed boxes show the dangling references and do not add states to the original graph.

## Decision tests

The fixed Good ballot planner values success at 1, failure at 0 and rejection at a stated retry value. It weights feasible Evil sets uniformly. The multicheckpoint primary comparison uses an equal mixture of five and seven other Approves, independent half-Fail play, retry value 3/20, and Reject on ties. The 48-cell grid crosses Fail probabilities 1/4, 1/2 and 3/4, retry values 1/10, 3/20, 1/4 and 3/10, and four vote scenarios (four, five or seven other Approves, or the five/seven mixture). Reference regret evaluates both selected actions under true reference dynamics. No comparable objective exists for the two Evil checkpoints. Isolated guard tests do not execute whole generated graphs.

The **synthetic** Quest 4 threshold mutation changes two required Fails to one. Under deterministic cap-two Evil play with five other Approves and retry 3/20, the fixed vote changes Approve → Reject, with reference regret 73/580. Under independent half-Fail play both choose Approve. Three of 12 exploratory independent-card policy/retry settings flip, all on the same case. Separately, coarsening an archived public failure tally to 2+ changes 66 of 232 legal observations. A later decision that consumes the new observation was outside the one-step test. A separate support-only replay reached P8’s next claim. Exact two Fails and coarse 2+ both preserve 42 compatible worlds. In a legal counterfactual, exact three Fails leaves eight worlds and 2+ restores 42. Evil has already won on both branches, and the existing planner has no claim objective. Neither yields a measured decision consequence.

In the separate P5 Quest 5 pilot, removing the exact prior tally broadened support 61 → 66 with Approve preserved and zero regret. The P8 private-clue control remained at 34 worlds. In the five-cut preregistered Quest 5 study, one cut broadened from 45 to 46, changing action values without changing the vote. The other four cuts preserved support and values. All 20 sensitivity pairs preserved the vote and zero regret. The five cuts come from distinct games, some with shared seeds. Q5-01 shares its game with the earlier P5 and P8 sentinels. Only Q5-01 changed support. Equal support can still yield different posterior weights under a likelihood model.

**Exploratory Q5-01 counterexample.** With five other Approves, independent half-Fail play and retry value 1399/4140, the exact-tally vote is Approve and the coarsened-tally vote is Reject. Reference regret is 1/1035. The retry value was chosen after inspection as the midpoint between the exact and coarse Approve values. This is a separate example of policy dependence outside the 20 locked sensitivity comparisons.

## Figures

![Side-by-side Percival state graphs, with the impossible Opus guard highlighted in red](figures/01-archived-opus.svg)

**A. Archived Percival Opus.** The red edge contains impossible counts 4 and 5. Counts 2 and 3 are legal. Blue identifies declared states.

![D01 reference and Sonnet state graphs, with their different transition labels](figures/02-d01-local-equivalence.svg)

**B. D01 Sonnet, call 13.** Teal marks candidate action-label differences. The evidence supports a preliminary reading of local branch equivalence. Edge labels summarize the branch conditions. The DOT and SVG tooltips preserve verbatim guards and effects.

![D01 Mini state graph beside the rules reference, with two dashed undefined endpoints](figures/03-d01-undefined-endpoints.svg)

**C. D01 Mini.** The JSON passed schema validation. The dashed boxes are references to undefined destinations. The submitted initial pointer also fails to resolve. The reference shows the resolution edges absent from the generated graph.

![Reachability diagram contrasting impossible guard outcomes and reachable tally changes](figures/06-reachability.svg)

**D. Reachability and decision effects.** The archived guard's extra counts are unreachable. Tally coarsening changes reachable observations, and the next claim has no objective in the fixed ballot planner.

### Figure index

| Figure | Interpretation | Exports |
| --- | --- | --- |
| 1. Archived Opus | Eight exact state-aware edges with an impossible 4–5 Fail clause highlighted. | [DOT](figures/01-archived-opus.dot) · [SVG](figures/01-archived-opus.svg) · [PNG](figures/01-archived-opus.png) |
| 2. D01 Sonnet | Parallel vote and resolution paths show aliases with scoped local equivalence pending human review. | [DOT](figures/02-d01-local-equivalence.dot) · [SVG](figures/02-d01-local-equivalence.svg) · [PNG](figures/02-d01-local-equivalence.png) |
| 3. D01 Mini | Two transitions point to undeclared states. | [DOT](figures/03-d01-undefined-endpoints.dot) · [SVG](figures/03-d01-undefined-endpoints.svg) · [PNG](figures/03-d01-undefined-endpoints.png) |
| 4. Projected recall | Exact projected precision and recall, macro-averaged by output. Denominators are in parentheses. | [DOT](figures/04-projected-recall.dot) · [SVG](figures/04-projected-recall.svg) · [PNG](figures/04-projected-recall.png) |
| 5. State-aware outcomes | Full state-aware exact edge agreement among scorable and all outputs, alongside unscorable graphs. | [DOT](figures/05-state-aware.dot) · [SVG](figures/05-state-aware.svg) · [PNG](figures/05-state-aware.png) |
| 6. Reachability | Impossible guard branches and reachable tally changes are distinct. Later tally-sensitive actions remain untested here. | [DOT](figures/06-reachability.dot) · [SVG](figures/06-reachability.svg) · [PNG](figures/06-reachability.png) |
| 7. Synthetic Quest 4 | Five other Approves, retry 3/20, and uniform feasible Evil-set weights. The threshold change flips the vote under deterministic play. | [DOT](figures/07-synthetic-threshold.dot) · [SVG](figures/07-synthetic-threshold.svg) · [PNG](figures/07-synthetic-threshold.png) |
| 8. Quest 5 ablation | Q5-01 changes support and values. The five dependent cuts preserve votes under the locked planner. | [DOT](figures/08-quest5.dot) · [SVG](figures/08-quest5.svg) · [PNG](figures/08-quest5.png) |

## Reproduce the package

The public [ledger](evidence.json) gives per-call counts, scoped planner values and source checksums without original prompts, logs, billing IDs or reviewer material. From repository root, with Python 3.10+, run:

~~~text
python -B research/world-model-evaluation/verify.py
python -B -m unittest discover -s research/world-model-evaluation
~~~

Use the pinned WASM renderer (verified on Windows 11 with Python 3.11.13 and Node.js 22.18.0). Reuse an existing install with the exact package versions or install them in the isolated prefix below. The renderer requires that prefix. Graphviz WASM generates the SVG and resvg rasterizes it at 2.5× for PNG. Native Graphviz 12.2.1 previously crashed and this workflow has no native fallback. Historical PR #2 and local blog scripts may retain native options. Use this package’s renderer for the figures here. View Figure A at full SVG width for the complete guard text.

~~~text
npm install --prefix ../avalon-graphviz-tools --no-audit --no-fund @viz-js/viz@3.32.0 @resvg/resvg-js@2.6.2
python -B research/world-model-evaluation/render.py --wasm-modules ../avalon-graphviz-tools
~~~

Verify published bytes before rerendering because fonts and rendering engines can affect exports. For authorised archive custodians, the retained source digests support raw-to-score reproduction. Local hashes bind bytes. Independent timestamping and custodian attestation of sealed-case exclusions remain open. Archived checkpoints abstract away full-game transitions and free-text observations, including sequential claim history at D06. The public checkout reproduces all tables and figures from the derivative ledger. The controlled archives are required for the archive check.

The read-only check verifies raw SHA-256 before recomputing results. For each of the three PR #2 JSON fixtures, it accepts either the historical Windows checkout bytes recorded in the evidence ledger or the exact Git blob bytes pinned at PR #2 commit f19876b. These are two explicit digest sets. The verifier never converts line endings before hashing and rejects any other byte sequence with the filename and expected digests. The remaining local archive receipts still require their exact archived bytes. After provenance passes, the verifier parses JSON and compares recomputed results separately, retaining the original checkout receipts. Point the command at the pinned PR #2 checkout or a directory containing its exact fixture and script blobs.

~~~text
python -m pip install jsonschema
python -B research/world-model-evaluation/extract_evidence.py --check --approved-blog PATH_TO_PINNED_PR2_CHECKOUT/analysis/world_model/blog
python -B -m unittest discover -s research/multicheckpoint-development-v1
python -B -m unittest discover -s research/multicheckpoint-development-v1/semantic-secondary-v1
python -B PATH_TO_PINNED_PR2_CHECKOUT/analysis/world_model/blog/reproduce.py
python -B -m unittest discover -s PATH_TO_PINNED_PR2_CHECKOUT/analysis/world_model/blog
~~~

## Limitations and research extensions

Six purposive cuts are a feasibility sample. Repeats share inputs and model routes. Exact structure mixes vocabulary adherence and substantive disagreement. Finite checks do not establish semantic correctness of whole graphs. Planner regret is conditional on the specified objective and policy, and does not describe the historical player's decision. The 12-attempt natural validation study remains unexecuted.

For ACL, prioritise independent annotation, report scope and abstentions, and test a preregistered checkpoint sampling frame. Develop a typed representation that separates rule errors, observation changes and naming differences. For ICML, test whether executable semantic interventions predict policy changes across tasks under matched objectives, including outcomes whose effect appears only after a later observation. A useful falsifier is high structural agreement that predicts the same executable behavior and regret after controlling representation differences.
