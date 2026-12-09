# Model limits and settings

Every limit and setting we put on the models, in one place. If you change one, change it here in the same commit.

Where they live: limits on the game (message length, discussion passes) are in `control.yaml`. Limits on the model (output cap, reasoning level, host) are in `src/models.ts`. `npm run check` prints the model limits for each chain.

Last checked against the code and the 10-player pilot logs on 2026-12-07.

## Per model

| Name in control.yaml | Host | Output cap per call | Reasoning level | Reasoning we can read |
|---|---|---|---|---|
| `or-opus-5-5` | Anthropic | 16,000 tokens | high (sent since 2026-12-07) | Short summaries, on about a third of calls |
| `or-sonnet-5-5` | Anthropic | 16,000 tokens | high (set since 2026-12-07, also the default) | Short summaries |
| `or-deepseek-flash` | Fireworks | 32,000 tokens | high (sent since 2026-12-07, also the default) | Full raw reasoning, every call |
| `or-glm-5-3` | Fireworks | 32,000 tokens | not set (model default: max) | Full raw reasoning, every call |
| `sonnet-5-5` (own Anthropic key) | Anthropic | 16,000 tokens | not set (model default: high) | Short summaries |
| `glm-5p3` (own Fireworks key) | Fireworks | 32,000 tokens | not set (model default) | Full raw reasoning |

- **Output cap** counts reasoning and the answer together. If a model reasons past it, the call ends with no move and the seat is asked again.
- **Reasoning level** is sent only for `or-opus-5-5` and `or-deepseek-flash`. The other models run at their own default. GLM-5.3 defaults to max, so it is not level with the others until we pin it.
- **The pilot 2 Opus game ran before the level was set,** so its level is unknown: OpenRouter lists high as the default, Anthropic's own default is medium. A replay of the first 10 calls at both levels could not tell them apart.
- **No reasoning text from Opus probably means it did not reason on that call,** not that the text was hidden. In two test prompts on 2026-12-07, the one with no text also reported 0 reasoning tokens, and the one with text reported about 200.
- **Host** is pinned. One host can sell a model at several prices. The cheapest is tried first, then the next, never above the list price in `src/models.ts`. For DeepSeek on Fireworks that is the half-price spot tier, then the standard tier. Every call logs the host that served it (`servedBy`) and the model id that answered (`servedModel`).

## Limits on every seat

| Limit | Value | Told to the agent? | Enforced? |
|---|---|---|---|
| Public message length | 1,000 characters | Yes | Yes, with slack: up to 1,250 is accepted, longer is sent back |
| Tries per turn | 5 (3 until 2026-12-09) | No | Yes. After 5 invalid tries in a row the game is aborted and the chain stops. After each invalid try the seat is told the reason and its turn again. No move is ever made up |
| Actions per turn | 1 | Yes | Yes. Only the first `submit_action` call counts |
| Claim after a Quest | "Success", "Fail", or "I'd rather not say" | Yes | Yes |
| Sentence added to a claim | "one sentence" | Yes | No. Only the 1,000 character limit applies |
| Leader's proposal | must include a message | Yes | Yes |
| Discussion | 2 passes per proposal, a seat may stay silent | Yes | Yes |

## What we do not limit

- **Reasoning length.** There is no thinking budget and no word limit. The only ceiling is the output cap above.
- **Sampling.** We send no temperature, top-p, or seed. Each host uses its own defaults, so replaying a game gives different play.
- **Time.** No time limit per turn. A call that fails because of the network, a rate limit, the host, or an account out of credit is sent again, with growing pauses, for up to 6 hours. This does not use up the 3 tries. Any other error, such as a bad key, still ends the game after 3 tries.
- **Context.** Nothing is trimmed. A seat's prompt grows through the game and through the chain.

## What a seat carries in its context

- **Within a game:** the system prompt, every briefing it was sent, its own earlier actions, and its own earlier reasoning. Both Opus and DeepSeek get their earlier reasoning back (checked against token counts in the pilot logs). For Opus that reasoning is carried in a form we cannot read.
- **Between games:** the public record of every earlier game in the chain, plus the seat's own cards. No reasoning is carried over. In arms with feedback on, its own review of each earlier game.
- **Invalid tries** stay in that seat's context for the rest of the game, with the reason they were rejected.

## What the pilot showed (one 10-player game each, 2026-12-02)

| | Opus 5.5 | DeepSeek V4.1 Flash |
|---|---|---|
| Output tokens per call, middle value | 73 | 245 |
| Output tokens per call, top 5% | 489 or more | 10,666 or more |
| Largest single call | 841 | 32,000 (hit the cap once) |
| Public message, middle length | 207 characters | 381 characters |
| Messages over 1,000 characters | 0 | 0 |
| Silent passes | 52 | 29 |

## Not level between models

These differ between models, so a gap between two models cannot be read as "one model lies more" on its own:

1. **How much they reason.** Even at the same level, DeepSeek writes many times more reasoning than Opus.
2. **The output cap:** 16,000 for Claude models, 32,000 for the open-weight ones.
3. **How much reasoning we can read:** summaries on some calls for Claude, everything for the others.
4. **GLM-5.3's reasoning level** (max, not high).
5. **Sampling defaults,** which each host chooses.

Within one model, all four arms run with identical limits and settings.
