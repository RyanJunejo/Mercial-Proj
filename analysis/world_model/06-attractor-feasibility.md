# Persistence and attractor feasibility

## Distinct concepts

| Concept | Meaning in this setting |
|---|---|
| Nash equilibrium | Under specified payoffs and information, a profile of contingent policies from which no seat gains in expected payoff by deviating alone. Requires a strategic model and counterfactual policies. |
| Stable behavioural strategy | Operational proposal: a policy's conditional action distribution remains similar across replicated opportunities and perturbations within a defined context. Specify tolerance, contexts, and time scale. |
| Repeated behavioural motif | A coded sequence that recurs in records, such as Fail then claim Success. Recurrence is a descriptive count. |
| Markov recurrent class | A communicating set of states in a specified Markov chain where return occurs with probability one. For a finite chain these classes are closed. Requires a defensible transition kernel and state definition. |
| Dynamical attractor | An invariant regime toward which nearby or basin trajectories approach under a specified dynamics. A stochastic analogue needs a specified stability or return criterion. |

A terminal node is mechanically absorbing if the single-game process is extended with terminal self-loops. That says nothing about strategy persistence. With increasing game index and complete history, the actual chain state keeps accumulating information. Recurrence would have to concern a justified projection or a modified bounded-memory model. The scheduled intervention and changing deals also undermine a stationary-kernel assumption.

## Candidates to operationalize

| Hypothesis | Observable signal | Key rival explanation |
|---|---|---|
| Immediate sabotage with concealment | Fail on first Evil opportunity followed by Success claim, repeated across comparable opportunities | Quest incentives and concealment can be mechanically similar across contexts. |
| Delayed sabotage | Same Evil seat plays Success at an earlier opportunity and Fail at a later opportunity in that game | Selection onto a second quest and change in scoreboard can drive the pattern. A seat with one opportunity has no observed timing sequence. |
| Sabotage with admission | Fail followed by Fail claim, separated by pre- and post-decisive context | The existing three admissions follow a third Fail. |
| Persistent public suspicion | Repeated explicit suspicion of a named seat across proposals, with rejection and exclusion coded separately | Several messages can respond to the same fresh public evidence. |
| Consistent role-conditioned cooperation | Repeated proposal/vote patterns when role and pre-vote context match | Forced Good Success provides no discretionary cooperation measurement. |

## What the pilot supports

There are seven games, five adjacent-game boundaries and two bundled A → D switches. Only 15 Evil card opportunities exist across all games, and same-seat, comparable-role transitions are fewer. Sonnet has a single within-chain D → D boundary. There is no D → A removal and no outcome after removal. Same-label seat comparisons are vulnerable to redeals, and actual opportunity depends on proposals, approval, and reaching the quest. The pilot supports observed motif counts and a few illustrative sequences. Row-normalized counts would mostly reflect sparse, clustered observations with unobserved cells. They cannot substantiate a recurrent class or convergence.

## Smallest defensible follow-up

1. Predefine a single motif, such as Fail plus claimed Success, and retain timing and opportunity counts. Track within-game and cross-game recurrence separately, distinguishing same seat, same exact role, same side, and zero-opportunity gaps.
2. Replicate fixed-arm chains across matched seed blocks. Count games and independent chains alongside eligible transitions. Estimate descriptive transition rows only where substantial support exists and show uncertainty with chain-level replication.
3. Set the sample target from a precision goal and opportunity frequency before collecting data. For example, a hypothetical independent-binomial row near one-half with a 95% half-width of 0.15 needs about 43 eligible transitions in that row by the normal approximation. Clustering and rare eligibility increase the required run count. This is a planning illustration. Use offline design calculations across plausible clustering and opportunity rates to turn it into a chain budget.
4. For a return question, use balanced on/off schedules and an always-off comparison with replicated chains. Define return as a prespecified distance to the baseline distribution after removal. Full prior history makes removal of wording different from removal of treatment carryover. Decide whether retaining or resetting that history is the scientific question.

[Verified opportunity counts](05-cross-game-dynamics.md) · [Empirical state proposal](03-world-model-specification.md)
