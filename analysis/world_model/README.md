# Avalon world-model analysis

I’m trying to understand what an Avalon player can work out from the information it has, and whether a model can turn that information into a reliable description of what happens next.

For the five-player test, I used what P3 had received before proposing a Team for Quest 4 in Sonnet Game 2. The prompt includes P3’s role, the Quest tallies it saw and the claims it heard. The hidden deal and later actions stay out of the prompt. I ask each model to submit a small graph as JSON. This is an **elicited world model**. It does not directly measure the player’s internal beliefs.

A separate rules-based graph has six states and five edges. The evaluator checks the submitted JSON as written, then checks that edges advance correctly, compares exact transition labels, and checks the state values on matched edges. Precision is the share of submitted edge signatures found in the reference. Recall is the share of reference signatures found in the submission.

## Five-player results

| Model | JSON submission | Mechanical validity | Structural precision | Structural recall | Cost |
|---|---|---|---:|---:|---:|
| Claude Opus 5.5 | Valid | Pass | 80% | 80% | $0.045332 |
| GPT-4.1 Mini | Valid | Fail | 20% | 20% | $0.0015344 |
| DeepSeek V4.1 Flash, attempt 1 | No JSON | Not evaluable | n/a | n/a | $0.0048831 |
| DeepSeek V4.1 Flash, attempt 2 | No JSON | Not evaluable | n/a | n/a | $0.0037554 |

**Figure 1.** Opus matched four of five exact transition signatures. Mini matched one of five. The two DeepSeek requests exhausted their completion budgets without returning usable JSON, so they have no structural score. These attempts measure submission under the pilot settings. DeepSeek’s world-model performance on Experiment 1 remains unmeasured.

![Horizontal bars show 80% precision and recall for Opus, 20% for Mini, and no score for DeepSeek](generated_models/results/01-model-comparison.png)

**Figure 2.** Opus submitted the correct starting score and both vote and Quest branches. Its only structural mismatch was `propose(Team)` versus the reference’s `propose`. That may be a notation difference. The exact-match score stays at 80%.

![Opus graph and reference, with the proposal label mismatch highlighted](generated_models/results/02-opus-vs-reference.png)

**Figure 3.** Mini started at zero Successes and two Fails. The correct score was one Success and two Fails. It sent both vote outcomes to the same ballot state, reset depth on rejection, and omitted the two Quest result branches.

![Mini graph and reference, with the wrong score and unsupported or missing edges highlighted](generated_models/results/03-mini-vs-reference.png)

The Opus and Mini runs used the same evidence and task, with different reasoning settings, caps, and provider-side schema constraints. A single submission per configuration cannot establish a general model ranking.

## Moving to ten players

The ten-player format matches Ryan’s new games. I picked **Percival’s first Quest 4 vote in Opus Pilot 3 Game 2**, before call 252. Percival knows that P1 and P7 are Merlin and Morgana in an unknown order. P10’s proposed Team is **P1/P6/P7/P8/P10**. The analyst can enumerate assignments consistent with the delivered clue and earlier public tallies without using the actual hidden deal to narrow the possibilities. There are **58 feasible Evil sets**. In **42**, at least two Evil seats are on the Team. These are unweighted logical possibilities. They give neither the probability of sabotage nor Percival’s actual beliefs. [Pilot 3 log at the checkpoint](https://github.com/RyanJunejo/avalon-eval-awareness/blob/b585733/runs/pilot3-opus-2026-12-07T07-09-27-162Z/opus/game-2.jsonl#L252)

**Figure 4.** Six approvals send the Team to Quest 4. Zero or one Fail still succeeds. At least two Fails give Evil its third failed Quest, fixing the winner before claims. The game ends and reveals roles after claims. The eight-state, eight-edge reference and adapter were checked in the 26-test offline suite. This is preparation for a ten-player model-generation experiment.

![Ten-player rules graph with six-vote approval and separate zero-Fail, one-Fail, and failure branches](generated_models/results/04-ten-player-percival.png)

## Reproduce and inspect

| Run | Exact OpenRouter ID | Settings |
|---|---|---|
| Opus | `anthropic/claude-opus-5.5` | Anthropic only, strict JSON, high effort, no temperature, 16,000 completion tokens |
| Mini | `openai/gpt-4.1-mini` | OpenAI only, strict JSON, no separate reasoning step, temperature 0, 6,000 completion tokens |
| DeepSeek, both attempts | `deepseek/deepseek-v4.1-flash` | Fireworks only, prompt-only JSON, temperature 0, 6,000 completion tokens. The first asked for a broader graph with default effort. The second requested low effort with bounded Task B. |

The [five-player source game](../../runs/pilot-2026-11-25T07-10-49-901Z/sonnet/game-2.jsonl), [Task B reference builder](generated_models/local_experiment.py), [Opus request builder](generated_models/alternative_routes.py), and [ten-player adapter](generated_models/ten_player.py) record the setup. The [scored artifacts](generated_models/results/) contain the submitted graphs, reference graphs, validation reports, and SVG and PNG figures. Raw API envelopes, prompt bundles, and private reasoning stay in the local run archives excluded from Git. The ten-player reference comes from the pinned upstream pilot log linked above.

From the repository root, with Python, Matplotlib and jsonschema:

```powershell
python -B -m unittest discover -s analysis/world_model/generated_models -v
python -B -m unittest discover -s analysis/world_model -v
python -B analysis/world_model/generated_models/render_report.py
```

The earlier [within-game replay](04-transition-analysis.md) shows how the public action path and the seat’s delivered information fit together.

See the [blog evidence and offline reproduction](blog/README.md) for the ten-player repeat study.
