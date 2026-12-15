"""Run the offline decision pilot and compare archived graphs without editing them."""

from collections import Counter, defaultdict
from dataclasses import replace
from fractions import Fraction

from percival_oracle import Checkpoint, Oracle, PERCIVAL, SEATS, State

RETRY_VALUE = Fraction(15, 100)


def ballot_fixture(own_vote, other_approvals):
    others = [seat for seat in SEATS if seat != PERCIVAL]
    return {**{seat: i < other_approvals for i, seat in enumerate(others)}, PERCIVAL: own_vote}


def utilities(model, other_approvals):
    worlds = model.checkpoint.evil_sets()
    values = {}
    for action, vote in (("Approve", True), ("Reject", False)):
        successor, _ = model.ballot(State(), ballot_fixture(vote, other_approvals))
        if successor.phase == "proposal":
            values[action] = RETRY_VALUE
            continue
        successes = 0
        for evil in worlds:
            fail_seats = frozenset([seat for seat in model.checkpoint.team if seat in evil][:2])
            _, observation = model.resolve(successor, evil, fail_seats)
            successes += observation["result"] == "Success"
        values[action] = Fraction(successes, len(worlds))
    return values


def choose(values):
    return "Reject" if values["Reject"] >= values["Approve"] else "Approve"


def planning_comparison(reference, candidate, other_approvals):
    base = utilities(reference, other_approvals)
    altered = utilities(candidate, other_approvals)
    baseline_action, candidate_action = choose(base), choose(altered)
    return {"reference_values": {k: str(v) for k, v in base.items()},
            "candidate_values": {k: str(v) for k, v in altered.items()},
            "reference_action": baseline_action, "candidate_action": candidate_action,
            "reference_regret": str(base[baseline_action] - base[candidate_action])}


def observation_differences(reference, candidate):
    """Compare both models on each legal card input to the bounded slice."""
    cards = State(phase="cards", leader="P1")
    result = Counter()
    for evil in reference.checkpoint.evil_sets():
        for fail_seats in reference.checkpoint.legal_fail_sets(evil):
            expected, obs = reference.resolve(cards, evil, fail_seats)
            actual, candidate_obs = candidate.resolve(cards, evil, fail_seats)
            if actual != expected:
                result["successors"] += 1
            if candidate_obs != obs:
                result["observations"] += 1
    return dict(result)


def edge_keys(graph, state_aware=False):
    states = {state["id"]: state for state in graph["states"]}
    incoming = defaultdict(list)
    for edge in graph["transitions"]:
        incoming[edge["target"]].append((edge["action"], edge["outcome"]))

    def state_key(node):
        state = states[node]
        key = state["depth"], state["phase"]
        if not state_aware:
            return key
        fields = ("quest", "leader", "successes", "failures", "rejections", "winner", "terminal")
        # For this layered slice, the incoming outcome distinguishes the two claims states.
        return (*key, *(state[field] for field in fields), tuple(sorted(incoming[node])) if state["phase"] == "claims" else ())

    return Counter((state_key(edge["source"]), edge["action"], edge["outcome"], state_key(edge["target"]))
                   for edge in graph["transitions"])


def structural_comparison(candidate, reference):
    projected, expected = (edge_keys(graph) for graph in (candidate, reference))
    actual_aware, expected_aware = (edge_keys(graph, state_aware=True) for graph in (candidate, reference))
    missing, unsupported = expected_aware - actual_aware, actual_aware - expected_aware
    return {
        "projected_unique": [len(projected), len(expected)],
        "projected_matched": len(projected.keys() & expected.keys()),
        "physical_edges": [projected.total(), expected.total()],
        "state_aware_matched": (actual_aware & expected_aware).total(),
        "missing_state_aware": list(missing.items()),
        "unsupported_state_aware": list(unsupported.items()),
        "claim_continue_contexts": sorted(
            {key[0][-1] for key in actual_aware if key[1:3] == ("claim", "continue")}),
    }
