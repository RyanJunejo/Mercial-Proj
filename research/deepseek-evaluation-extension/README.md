# DeepSeek development extension - completed cohort

The frozen 30-attempt manifest (77b26a37ced80d4e4e96229ee4a336bf3830f62076083c496d3aadb28b3389e1) was executed as six Stage B and 24 Stage C requests. All 30 settled, including two length stops at D03 slot 19 and D04 slot 26. Both reached the 16,000 completion cap; reported reasoning counts were 15,667 and 15,475 respectively. Neither entered structural denominators. The historical five-player failures are outside this cohort.

## Four-model comparison

All models have 30 attempts across the same six purposive development checkpoints. P/R are macro means of defined per-output exact projected ratios, with denominators in parentheses. Full state-aware exact edge agreement is conditional on scorable outputs; demonstrated full / attempts also reports the unconditional count. Mechanical passes are conditional on schema validity.

| Model | Schema valid / attempts | Mechanical pass / valid | P (n) | R (n) | Full / scorable | Full / attempts |
| --- | --- | --- | --- | --- | --- | --- |
| GPT-4.1 Mini | 30/30 | 6/30 | 25.9% (26) | 15.0% (30) | 0/21 | 0/30 |
| Sonnet 5.5 | 30/30 | 25/30 | 45.8% (30) | 45.8% (30) | 5/30 | 5/30 |
| Opus 5.5 | 30/30 | 25/30 | 11.7% (30) | 11.7% (30) | 1/30 | 1/30 |
| DeepSeek V4.1 Flash | 28/30 | 19/28 | 89.6% (28) | 91.1% (28) | 9/28 | 9/30 |

All 28 schema-valid DeepSeek graphs were state-aware scorable. The nine mechanical failures all triggered duplicate projected transitions. This flag can arise from splitting an outcome, without establishing an incorrect rule. No full semantic accuracy or historical agent behavior was measured.

## DeepSeek by checkpoint

| Cut | Valid / attempts | Mechanical pass / valid | Projected P/R | Full exact / scorable |
| --- | --- | --- | --- | --- |
| D01 | 5/5 | 2/5 | 52.0% / 60.0% | 0/5 |
| D02 | 5/5 | 5/5 | 100% / 100% | 5/5 |
| D03 | 4/5 | 4/4 | 100% / 100% | 2/4 |
| D04 | 4/5 | 3/4 | 87.5% / 87.5% | 2/4 |
| D05 | 5/5 | 0/5 | 100% / 100% | 0/5 |
| D06 | 5/5 | 5/5 | 100% / 100% | 0/5 |

D03 explicit impossible tally: all four evaluable D03 outputs specify failure counts {2,3,4}; independent legal support is 0 through 2. This is 4/4 evaluable (4/5 planned, one incomplete), all at one checkpoint. Slots 9 and 29 have full exact state-aware edge agreement despite this error. Slot 3 also marks the decisive claims-entry state terminal, while the reference leaves it live with Evil's win fixed. Slot 16 also has a state-aware mismatch. D06 all five have exact projected agreement and zero state-aware matched edges; the Stage B case splits the three claims into separate successor states rather than the reference's shared state. This latter interpretation is preliminary; exact-match disagreement does not certify semantic error. No independent human semantic adjudication or decision-consequence experiment was conducted for these outputs.

## Reproducibility and billing

The offline summarizer verified all 30 exact requests, unique generation identities, native billing records, cumulative costs, original archive hashes and exact rescoring. All 25 relevant offline development and secondary tests passed. Machine-readable results, per-cut metrics, usage and D03 verbatim guard evidence are in [results.json](results.json). The original 90 outputs and all 36 original publication checksums verify unchanged.

Provider: Fireworks, request route fireworks/spot; model deepseek/deepseek-v4.1-flash, native snapshot deepseek/deepseek-v4.1-flash-20260910. Reasoning high, 16,000 completion cap, same strict JSON task. Total 33,070 input and 304,277 completion tokens, including 283,373 reasoning tokens. Sum of HTTP latencies 2,260.9 seconds. Stage C charges $0.149592120; combined charges $0.184126296. No unresolved reservations or paid retries.

## Suggested article insertion

We added the model used in the main Avalon experiment, DeepSeek V4.1 Flash, to the same six-checkpoint world-model evaluation, with five repeated generation attempts per checkpoint and the same schema, token limit and exact scoring definitions. DeepSeek submitted schema-valid graphs in 28 of 30 attempts; two reached the completion limit. Among the 28 evaluable outputs, mean exact projected precision and recall were 89.6% and 91.1%, and nine matched every state-aware edge. These results describe adherence to our bounded reference representation across six development checkpoints.

The structural-semantic distinction also recurred in DeepSeek. At the selected Quest 4 checkpoint, the independent reference admits at most two Fail cards, yet all four evaluable DeepSeek outputs explicitly admitted three or four. Two of these graphs had full state-aware exact edge agreement. The fifth attempt was incomplete. This is a repeated counterexample within one information state. The interpretation is preliminary and awaits independent semantic adjudication; we did not measure downstream decision consequences of these generated models.

The earlier 90-generation publication package remains a distinct cohort. This report adds the separately frozen 30-attempt extension, not a change to the original figures or scores.


## Public reproduction

Run from the repository root:

    python -B research/deepseek-evaluation-extension/reproduce.py

The public derivative contains per-attempt metrics, costs and scoped D03 guard quotations, with no raw generation responses, reasoning traces, request bodies, billing IDs or reviewer materials. It reproduces the reported aggregates and checks the recorded schedule structure against the six checkpoints. Full raw-to-score verification was performed locally by the frozen scorer against the controlled archives. The public package preserves the original 90-generation evidence and its checksums as published at the earlier revision.
