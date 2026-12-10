# Task B route alternatives

Both DeepSeek/Fireworks failures are archived. The alternatives retain the exact bounded Task B system and user messages, P3 information boundary, temperature, 6,000-token completion cap, offline schema, evaluator, and six-state/five-edge reference. Only model, routing and API output protocol differ.

## Endpoint check

| OpenRouter model | Provider | Structured output | Reasoning | Context / maximum completion | Input / output per million | Estimated cost ceiling |
|---|---|---|---|---|---|---|
| `openai/gpt-4.1-mini` | OpenAI | Advertises `response_format` and `structured_outputs` | No separate reasoning step. Omit `reasoning`. | 1,047,576 / 32,768 | $0.40 / $1.60 | $0.0116 |
| `openai/gpt-4.1` | OpenAI | Advertises `response_format` and `structured_outputs` | No separate reasoning step. Omit `reasoning`. | 1,047,576 / 32,768 | $2.00 / $8.00 | $0.0580 |

The estimates use a planning allowance of 5,000 input tokens and the actual request cap of 6,000 completion tokens. They exclude any account-level credit purchase fees. Both models are listed as deprecated in OpenAI's model catalog, although both routes are still advertised on OpenRouter. The Mini strict route produced the first submitted graph in this pilot. The full model remains untested. Mini is the low-cost baseline. Full GPT-4.1 is the stronger instruction-following comparison at five times the token price. [Mini endpoint](https://openrouter.ai/api/v1/models/openai/gpt-4.1-mini/endpoints) · [Full endpoint](https://openrouter.ai/api/v1/models/openai/gpt-4.1/endpoints) · [OpenAI model catalog](https://developers.openai.com/api/docs/models/all)

## Protocol conditions

- **Prompt-only** preserves the earlier output protocol. It omits the unsupported reasoning parameter. Like the previous protocol, it can produce an invalid or empty submission.
- **Strict transport** adds `response_format: json_schema` and sets `strict: true`. The decoder schema omits `uniqueItems` on `proposal.eligible` because OpenAI's documented array keyword subset does not list it. The system prompt and offline validator keep the full schema, including uniqueness. This is a distinct output-protocol condition. Decoder constraints can improve syntax while leaving incorrect rules and missing transitions possible. [OpenAI schema subset](https://developers.openai.com/api/docs/guides/structured-outputs)

Each request pins OpenAI, disables fallback, requires parameter support, and explicitly disables Response Healing. The unchanged evaluator will use only submitted content. No repair or retry is part of the proposed protocol. [OpenRouter plugin controls](https://openrouter.ai/docs/guides/features/plugins/overview)

The [Mini strict result](../README.md#first-submitted-graph) is reported separately from the DeepSeek failures because the model, provider, and output constraint all changed. If the research objective shifts to comparing unconstrained JSON generation across models, use the prepared prompt-only condition instead.

Rebuild the proposals with `python -B analysis/world_model/generated_models/alternative_routes.py`. Run `python -B -m unittest discover -s analysis/world_model/generated_models -v` for offline validation. The preparation script does not submit any inference requests.
