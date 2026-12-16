# Results tables

## A. Experimental inventory

| Study | Units | Result | Source |
| --- | --- | --- | --- |
| Original five-player comparison | Two JSON submissions and two incomplete DeepSeek attempts | Mini 20%; Opus 80% exact projected precision and recall | Main branch world-model README |
| Archived ten-player Opus | One model submission | 8/8 state-aware edges; 4ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â€šÂ¬Ã…â€œ5 Fails admitted outside support | PR #2 graph excerpts |
| Opus repeats | 10 submissions on one cut | 9/10 full; 8/10 explicit impossible counts; 7/10 both; 9/10 preliminary coarsening labels; all parser abstentions | PR #2 repeat excerpts |
| Matched Percival generations | 10 attempts per model, one shared cut | mini 10/10 schema-valid, 0/10 full projected, all state-aware unscorable; sonnet 10/10 schema-valid, 10/10 full projected, 9/10 full state-aware; opus 10/10 schema-valid, 10/10 full projected, 10/10 full state-aware | Archived matched-results.json |
| Synthetic Quest 4 | One state plus vote and policy sensitivity | See H | PR #2 offline oracle and planner |
| Quest 5 observation loss | Five locked cuts plus P5/P8 feasibility pilot | See I | PR #2 anonymous histograms; local pilot |
| D01ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â€šÂ¬Ã…â€œD06 | 90 generations | See BÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â€šÂ¬Ã…â€œG | Recomputed from frozen development archives |
| Natural held-out validation | Zero executed | No held-out accuracy available | Separate sealed protocol |

## B. Completion

| Checkpoint | GPT-4.1 Mini | Claude Sonnet 5.5 | Claude Opus 5.5 |
| --- | --- | --- | --- |
| D01 | 5/5 | 5/5 | 5/5 |
| D02 | 5/5 | 5/5 | 5/5 |
| D03 | 5/5 | 5/5 | 5/5 |
| D04 | 5/5 | 5/5 | 5/5 |
| D05 | 5/5 | 5/5 | 5/5 |
| D06 | 5/5 | 5/5 | 5/5 |

Schema-valid: 90/90. Additional spend: $2.1139024; the three D01 pilot calls are excluded from that subtotal.

## C. Projected exact agreement by model

| Model | Mean precision (n) | Mean recall (n) | Settled cost, USD |
| --- | --- | --- | --- |
| GPT-4.1 Mini | 25.9% (26) | 15.0% (30) | 0.0306064 |
| Claude Sonnet 5.5 | 45.8% (30) | 45.8% (30) | 0.789300 |
| Claude Opus 5.5 | 11.7% (30) | 11.7% (30) | 1.369920 |
| All | 27.9% (86) | 24.2% (90) | 2.1898264 |

## D. Projected exact agreement by checkpoint

| Checkpoint | Mean precision (n) | Mean recall (n) |
| --- | --- | --- |
| D01 | 38.9% (15) | 33.3% (15) |
| D02 | 42.2% (15) | 35.0% (15) |
| D03 | 28.7% (15) | 28.3% (15) |
| D04 | 20.0% (15) | 18.3% (15) |
| D05 | 3.3% (15) | 3.3% (15) |
| D06 | 36.4% (11) | 26.7% (15) |

C and D report unweighted means of per-output ratios from [the ledger](evidence.json). Precision excludes empty generated projections. Recall includes all outputs with a defined reference denominator. Repeated generations share a checkpoint and the checkpoint sample was purposive.

## E. State-aware exact agreement

| Group | Full / scorable | Unscorable / all |
| --- | --- | --- |
| GPT-4.1 Mini | 0/21 | 9/30 |
| Claude Sonnet 5.5 | 5/30 | 0/30 |
| Claude Opus 5.5 | 1/30 | 0/30 |
| All | 6/81 | 9/90 |
| D01 | 2/12 | 3/15 |
| D02 | 3/15 | 0/15 |
| D03 | 0/15 | 0/15 |
| D04 | 1/10 | 5/15 |
| D05 | 0/14 | 1/15 |
| D06 | 0/15 | 0/15 |

## F. Mechanical diagnostics

| Flag | Occurrences | Outputs flagged / 90 |
| --- | --- | --- |
| Duplicate projected transitions | 15 | 15/90 |
| Initial state must exist at depth 0 | 17 | 17/90 |
| Invalid depth or terminal source | 13 | 7/90 |
| Undefined endpoint | 18 | 9/90 |
| Unreachable states | 19 | 19/90 |

Counts reflect frozen checker flags. An output can trigger multiple flags or flag multiple edges.

## G. Observed guards, isolated checks

| Call | Checkpoint | Impossible counts | Reachable change | Primary votes | Primary regret | Sensitivity flips / settings |
| --- | --- | --- | --- | --- | --- | --- |
| 3 | D03 | 3, 4 | False | Approve ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ Approve | 0 | 0/48 |
| 6 | D03 | 3, 4 | False | Approve ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ Approve | 0 | 0/48 |
| 10 | D02 | 2 | False | Approve ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ Approve | 0 | 0/48 |
| 20 | D03 | 3, 4 | False | Approve ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ Approve | 0 | 0/48 |
| 46 | D03 | 3, 4 | False | Approve ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ Approve | 0 | 0/48 |
| 49 | D03 | 3, 4 | False | Approve ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ Approve | 0 | 0/48 |
| 90 | D03 | 3, 4 | False | Approve ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ Approve | 0 | 0/48 |

The fixed planner also showed zero regret across those settings. The overlapping success/failure guard in call 56 is outside this deterministic splice.

## H. Synthetic Quest 4 threshold intervention

| Fixture | Reference Approve / Reject | Mutant Approve / Reject | Vote | Reference regret |
| --- | --- | --- | --- | --- |
| pivotal | 8/29 / 3/20 | 0 / 3/20 | Approve ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ Reject | 73/580 |
| nonpivotal | 8/29 / 8/29 | 0 / 0 | Reject ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ Reject | 0 |

Independent-card policy grid: 3/12 flips. These cells reuse the same state. The archived pivotal comparison used deterministic cap-two Evil play.

## I. Quest 5 information ablation

| Cut | Compatible worlds | Approve value | Reject value | Vote | Regret |
| --- | --- | --- | --- | --- | --- |
| Q5-01 | 45 ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ 46 | 61/180 ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ 31/92 | 11/45 ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ 28/115 | Approve ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ Approve | 0 |
| Q5-02 | 30 ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ 30 | 47/120 ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ 47/120 | 13/48 ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ 13/48 | Approve ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ Approve | 0 |
| Q5-03 | 101 ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ 101 | 397/1616 ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ 397/1616 | 3197/16160 ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ 3197/16160 | Approve ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ Approve | 0 |
| Q5-04 | 106 ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ 106 | 567/1696 ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ 567/1696 | 4107/16960 ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ 4107/16960 | Approve ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ Approve | 0 |
| Q5-05 | 106 ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ 106 | 587/1696 ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ 587/1696 | 4207/16960 ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ 4207/16960 | Approve ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ Approve | 0 |

The 20 locked sensitivity pairs in the histogram fixture preserved the selected vote and zero regret. Earlier separate feasibility pilot: P5 support 61 ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ 66 with Approve preserved and zero regret; P8 control 34 ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ 34. Only the later five-cut arithmetic is reproduced by the anonymous histogram fixture.

## J. Limits and validation

| Evidence | Current limit | Needed |
| --- | --- | --- |
| D01ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â€šÂ¬Ã…â€œD06 | Six purposive cuts, five draws per model per cut | New checkpoint sampling frame |
| Semantic flags | Single-review interpretation and mechanical evidence | Two independent readers and adjudication |
| Decision effects | Isolated guard substitutions and synthetic perturbations | Typed executable full-graph semantics and additional decision objectives |
| Natural validation | Unexecuted | Independent sign-off and separate approval |
| Public reproduction | Derived ledger and scoped examples | Controlled source archive for full raw-to-score replay |
