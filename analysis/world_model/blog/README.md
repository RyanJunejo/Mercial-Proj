# Avalon world models · Blog evidence and reproduction

This follow-up examines the ten-player Percival checkpoint from Opus Pilot 3, Game 2, immediately before P8's first Quest 4 vote. The original archived Claude Opus 5.5 submission and ten later exploratory calls are separate. Each repeat used Anthropic through OpenRouter, high reasoning, strict structured output, a 16,000-token completion limit, and disabled fallback and output repair. No seed was supplied. [Published checkpoint reference](../generated_models/results/ten-player-percival/reference.json)

## Results at this checkpoint

| Outcome | Count | Wilson 95% interval |
|---|---:|---:|
| Schema-valid repeats | 10/10 | 72.2–100% |
| All eight state-aware edges matched | 9/10 | 59.6–98.2% |
| Explicitly named impossible Fail counts | 8/10 | 49.0–94.3% |
| Both full state-aware match and explicit impossible counts | 7/10 | 39.7–89.2% |
| Preliminary public tally coarsening labels | 9/10 | 59.6–98.2% |
| Vote flips with the isolated failure guard under the fixed planner | 0/10 | 0–27.8% |

All ten repeats matched seven of seven projected signatures. Two claim continuations share a projected signature. The bounded checker flagged the collision in all ten, and state-aware alignment preserved both edges. Run 08 retained P10 as leader where the reference expected P1 in downstream states, leaving one of eight state-aware matches. **The frozen semantic parser abstained on all ten repeats.** The impossible-count and tally labels are single-review readings pending independent validation. For the two outputs whose guards only stated a lower bound, there was no explicit four- or five-Fail clause. One output did not clearly specify whether the failing tally was coarsened. The intervals assume independent Bernoulli draws and are descriptive for this configuration. These repeated calls share an input and provider, and no provider-side independence guarantee was available. [Sanitized per-repeat evidence](opus-repeats.json)

The original archived Opus graph separately matched all eight state-aware edges and explicitly allowed four and five Fails. The 58 compatible Evil sets at this checkpoint admit Fail counts zero through three. The oracle enumerates 232 legal deal/card-subset inputs. The extra outcomes are unreachable, so substituting the guard alone leaves action values and decisions unchanged. Coarsening a failing tally to 2+ changes 66 reachable observations without changing the successor state. The one-step planner stops before using the tally. Later decisions and the execution of whole generated models remain untested here. [Archived graph excerpts](percival-graphs.json) · [Offline oracle](percival_oracle.py)

## Synthetic threshold intervention and controls

The synthetic comparison changes Quest 4's threshold from two Fails to one. It keeps the pivotal ballot, uniform weights over compatible Evil sets, and a retry value of 3/20 fixed. Good always plays Success. Under the archived policy, up to two Evil Team members play Fail deterministically. The planner switches from Approve to Reject with reference regret 73/580. Under independent half-Fail card play, both models Approve. Over the exploratory grid of three independent Fail rates and four retry values, **3/12** settings flipped. These cells share one game state and are sensitivity settings, with no interpretation as prevalence or historical player choices.

In a separate bounded Quest 5 exercise, coarsening a prior successful Quest 4 tally expanded the compatible sets in one of five cuts from 45 to 46. Values shifted while the chosen vote stayed Approve. Four exact-zero controls retained the same support and values. None of the 20 prespecified sensitivity pairs flipped. The public package reproduces planner arithmetic from anonymous Evil Team count histograms. It does not reconstruct the cuts from gameplay logs or include seat-level histories. The five cuts do not supply five independent informative losses. [Quest 5 histogram fixture](quest5-histograms.json)

## Figures and sources

| Figure | Exports and scope |
|---|---|
| Archived structural match and impossible Fail counts | [SVG](01-structure-and-semantics.svg) · [PNG](01-structure-and-semantics.png). Counts compare the model's declared range with the oracle's legal support at P8's checkpoint. |
| Decision consequences | [SVG](02-decision-consequences.svg) · [PNG](02-decision-consequences.png). The synthetic pivotal vote crosses zero margin. The five Quest 5 decisions retain their signs. The small Q5-01 value change is below marker resolution. |
| Planner sensitivity | [SVG](quest4-policy-sensitivity.svg) · [PNG](quest4-policy-sensitivity.png). Cells report vote changes and reference regret for the independent-card grid. |
| Editable Graphviz diagrams | [Captions, alt text, and reproduction](graphviz/README.md). Full archived state and guard labels are easiest to read using the SVG at full width. |

## Offline reproduction

Run the following from the repository root. The numeric reproduction and tests use Python's standard library. Figure rendering additionally uses Matplotlib. Graphviz instructions are in the linked figure guide.

```text
python -B analysis/world_model/blog/reproduce.py
python -B -m unittest discover -s analysis/world_model/blog
python -B analysis/world_model/blog/render_figures.py
```

The shipped graph excerpts preserve state identities, transition directions, actions, outcomes, and all graph guards displayed in the comparison. The repeat excerpts retain structural fields and the evidence for the scoped guard and tally labels, plus token and cost counts. Submission and frozen-abstention statuses are archived outcomes. Recomputing those statuses from raw provider payloads is outside this package. The scripts do not open private logs, use credentials or make model calls. The sealed validation cohort is separate and remains unexecuted.
