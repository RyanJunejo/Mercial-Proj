# Avalon world-model generation

This study asks a model to generate a bounded transition graph from information available to a seat before it acts. It uses Sonnet Game 2, P3's Quest 4 proposal checkpoint. The evaluation pipeline is separate from the gameplay engine. It adapts strict capture, mechanical validation and reference-relative comparison from [World Model Suite, revision fe03c11](https://github.com/GaganaMD/world-model-suite/tree/fe03c11).

## First submitted graph

GPT-4.1 Mini via OpenRouter's OpenAI route returned **schema-valid JSON** containing five states and five edges. It **failed mechanical validity** because a rejection edge went from depth 2 back to depth 0. Its **structural precision and recall were both 20%**: one of five submitted edge signatures matched the six-state, five-edge rules reference, and even that edge carried an incorrect Quest score. The legal Team domain and three-vote threshold were correct. The model omitted both Quest result branches and oversimplified termination. Usage was 1,216 input and 655 output tokens, with a reported cost of $0.0015344.

[Comparison PNG](results/gpt-4.1-mini/comparison.png) · [Comparison SVG](results/gpt-4.1-mini/comparison.svg) · [Submitted model](results/gpt-4.1-mini/model.json) · [Rules reference](results/gpt-4.1-mini/reference.json) · [Validation report](results/gpt-4.1-mini/validation.json)

Two preceding DeepSeek/Fireworks attempts reached their completion cap without submitted JSON. They are generation failures, so structural and semantic scoring was unavailable. The later GPT-4.1 Mini run changed model, provider and output protocol together. It demonstrates that this setup can obtain a graph, with no causal attribution to an individual change.

## Protocol

Task A asks for feasible Evil pairs. Task B asks for a local graph without receiving those pairs or Task A's response. Both use the same decision-relevant projection of P3's delivered evidence. The bounded graph advances from proposal to ballot, then to rejection with a new proposal pending or approval with cards pending. Only the approved branch extends to the public Quest result at depth 3. The third Fail fixes Evil as winner while claims remain pending.

The evaluator parses submitted JSON only and never repairs it. It checks schema, depth and endpoints, then compares depth/phase/action/outcome signatures and state values. Semantic review of guards, visibility and terminal rules remains separate. The Mini run used strict JSON transport with provider fallback and Response Healing disabled. The transport schema omits the array uniqueness constraint, which the unchanged offline schema still checks.

## Reproduce locally

From the repository root, with Python, jsonschema and Matplotlib:

```powershell
python -B -m unittest discover -s analysis/world_model/generated_models -v
python -B -m unittest discover -s analysis/world_model -v
python -B analysis/world_model/generated_models/local_experiment.py prepare --task B
python -B analysis/world_model/generated_models/alternative_routes.py
```

Preparation and tests use no inference API. The scripts rebuild the checkpoint from the versioned pilot log. The Mini request body is checked against the historical SHA-256 in an offline test. The published snapshot contains the parsed graph, its rule reference, validation, and comparison figures. Request bundles, raw responses, reasoning traces and per-run metadata stay local. Paid runs require separately approved requests and use only the local OpenRouter credential from the ignored .env file.
