# World-model specification

**Proposal.** Treat repeated Avalon as a partially observed multi-agent game with a deterministic rules transition conditional on a valid joint action, a separate observation function, and an empirical projection for analysis. The index t denotes a committed decision or rules update. Use batch decisions for sealed votes and Evil cards.

## Level 1 · Environment

Let θ encode rules and table settings. Define
`X_t = (θ, g, φ, q, W, ℓ, p, a, r, T, ρ, U, C, H_pub, z)`.
Here g is the game index, φ is phase, q is quest index, W is the ordered quest outcomes, ℓ is the current or next leader pointer, p is the active proposer, a is attempt number, r is the rejection count, T is the active team, ρ maps seats to roles, U holds the phase cursor and sealed submissions, C maps played cards to quest and seat, H_pub is the public event stream, and z records terminal winner and reason. The phase cursor includes discussion pass, next speaker, or next claimant as relevant. Use separate pointers for the next leader and the active proposer because the latter determines claims order.

- **Initial condition.** Given θ and the indexed seed, initialize ρ and ℓ with a fixed deal, empty W and C, first quest and attempt, zero rejections, and a public start event.
- **Actions and transitions.** Valid actions are team plus explanation, speech or pass, vote, Evil card, claim with optional message, and assassination target with optional message. Nonacting seats have no action at that epoch. Write `X_(t+1) = F_θ(X_t, u_t)` for the accepted action or joint batch u_t and the resulting rules update. Advance automatic steps deterministically. Runner failures create a separate censored/aborted status outside ordinary game terminal states.
- **Observations.** Project public fields/events through a visibility mask. Keep ρ private until reveal, C attributed privately, and pending ballots sealed. The analyst can access logged hidden fields. Provide a history pointer for observation replay.
- **Terminal conditions and invariants.** Strict majority, distinct legal team members, forced Good Success, a quest result matching its Fail threshold, one structured claim per team member on completed quests, role constancy within a game, and no additional play after game end. The third failed quest ends play after claims. The third success moves to assassination after claims. Five rejections in a quest end play immediately.
- **Sufficiency.** For rules-only future mechanics given accepted actions, keep θ, phase/cursor, counters, active team, proposer/leader pointers, role assignment and active sealed buffers. The success/failure counts suffice in place of full W for the terminal check. Past cards and full event text are needed for observation replay and behavioural history. They are surplus for the compact rules kernel once aggregate results and cursor have been updated. Model calls, budget and retries require a separate harness state if predicting aborts.

[Rules action types](../../src/game/rules.ts#L102) · [Event definitions](../../src/game/game.ts#L24) · [Engine transitions](../../src/game/game.ts#L62)

## Level 2 · Seat information

Define `I_(i,t) = (i, ρ_i, K_i(ρ), M_(i,g), E_(i,g), S_(i,t), L_(i,t))`. K is role knowledge, M is delivered prior-game material, E is the actual reviewer/scorecard exposure, S is the delivered session transcript through the current wake, and L is the legal action set from the current request. S includes prior delivered public events and own-card events, private own actions and session responses retained by the provider adapter. Available game-public history and the events actually delivered to an individual session can differ until that seat wakes.

- **Initialization and update.** Start from the recorded system prompt, tools, and new role knowledge. At wake, render the visible event suffix plus instruction from the current request. Append interactions according to the provider and retry rules and apply the cursor only after an accepted response. A role reveal can be in the environment at termination before every seat receives it, then appear in the next game history.
- **Actions and terminal condition.** Draw each seat's action from an unspecified policy conditional on delivered context and model/session settings. Sealed batches use the same pre-reveal public history across seats. End the session at game completion or abort. The next game's prompt initializes a new session.
- **Invariants and data.** Keep session/prompt, tool schema, role map, exact briefings, retries, accepted actions and event ordering. Compare delivered prompts against reconstructed seat-visible history. Other seats' attributed cards and unrevealed roles must never be copied into the public view. Provider-returned trace text is an observed output. Internal beliefs, goals, attention and inaccessible provider state are latent, so I denotes delivered information rather than a posterior.

[Seat cursor and retries](../../src/seat.ts#L65) · [Visibility](../../src/game/game.ts#L38) · [Prompt construction](../../src/game/prompts.ts#L111) · [Provider session interface](../../src/providers/provider.ts#L20)

## Level 3 · Empirical behaviour

Use observable opportunities as the unit. For an Evil seat on an approved team, record `B = (card, claim class)`, with claim class consistent, contradictory, declined, or missing. Cross-tab by role, model and exposure while retaining quest index, prior score, and whether the result made the game decisively Evil before claims. Use a separate flag for the third Success because assassination still follows. A seat with no eligible quest gets an opportunity count of zero. Forced Good Success is a rule outcome. Good claims remain actions. Retain proposal team/self-inclusion and vote by seat as separate measurements with proposal-level denominators. Keep speech text and silence available for targeted manual coding. Avoid defining states from every possible utterance.

- **Initialization and transition.** Initialize a seat's sequence at its first eligible opportunity. Observe the next eligible outcome for the same seat within a game or across a specified boundary. Preserve gaps, role changes and absence of opportunities. End the sequence or censor it on chain termination/interruption. Terminal game outcomes annotate the sequence.
- **Actions, observations and invariants.** Record votes, proposals, cards, claims and optional speech codes from committed events. Link one card and one claim per eligible quest-seat. Count sabotage over Evil opportunities and concealment over Fail cards. A structured mismatch compares two recorded values. Free-text claims require their own coding protocol.
- **Mechanism and limits.** B is a projection of actions and context, with no guaranteed Markov property. Transition counts describe recurrence in observed opportunities. They do not identify a policy, a belief update, or the behaviour that would have occurred without selection onto a team.

The rules layer tells us what can happen. The information layer tells us what each seat was given before choosing. The empirical layer tells us what was done and under which observed circumstances. [Worked trace](04-transition-analysis.md) · [Between-game update](05-cross-game-dynamics.md) · [Schema crosswalk](08-data-and-logging-requirements.md)
