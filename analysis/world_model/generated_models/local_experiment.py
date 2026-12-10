"""Bounded P3 inference and graph tasks. Preparing and evaluating are offline."""

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from jsonschema import Draft202012Validator

from experiment import HERE, MODEL, SOURCE, decision, openrouter, package, persist, read_log
from evaluation import reject_constant, render, signatures, unique_object

ROOT = HERE.parents[2]
LEGACY = HERE / "runs" / "20261207T135837Z-6752dd9b"
SCHEMAS = json.loads((HERE / "local-schemas.json").read_text(encoding="utf-8"))
MAX_TOKENS = 6000
INPUT_ALLOWANCE = 5000
MAX_ESTIMATE = (INPUT_ALLOWANCE * .30 + MAX_TOKENS * .80) / 1_000_000
SEATS = ["P1", "P2", "P3", "P4", "P5"]
RULES = (
    "Exactly two Evil seats. Good players automatically play Success; Evil can play Success or Fail. "
    "A Team of three distinct seats may include or omit the leader. Discussion precedes a sealed ballot. "
    "At least three Approve votes are required. Leadership rotates on either vote outcome. "
    "Rejection increments the Quest rejection count; the fifth rejection ends the game for Evil. "
    "One or more Fail cards fails Quest 4. The Fail count is public; card attribution is private. "
    "Each Team member then makes an unverified public claim. The third failed Quest fixes the winner as Evil "
    "but the game ends and roles are revealed only after those claims. If neither tally reaches three, "
    "claims precede the next Quest. Three successful Quests trigger assassination after claims."
)
SCOPE = (
    "Use depth 0 for P3's proposal decision, depth 1 for the ballot pending after any legal Team is "
    "proposed, depth 2 for ballot resolution, and depth 3 for the public Quest result if approved. "
    "Collapse discussion into the proposal-to-ballot step. Stop the rejected branch at the next proposal, "
    "and the approved branch before claims. A horizon cutoff is not a terminal state. Represent Teams "
    "as one parameterized action, without branching by Team membership, particular ballots or card identities. "
    "Use phases proposal, ballot, cards, claims and actions propose, vote, resolve, with outcomes "
    "submitted, approved, rejected, success, fail. Use one state per outcome when its counters differ. "
    "Provide concise guard and effect strings; no probabilities. Do not output an Evil-pair estimate in this task."
)


def approved_package(task):
    _, _, source, _, _ = package("C")
    rows = read_log(SOURCE)
    line, _, info, _, pairs, _ = decision(rows, "P3", "propose", 4)
    if info.role != "Servant" or info.known_evil or len(info.quests) != 3:
        raise ValueError("Unexpected checkpoint information")
    briefs = [rows[i - 1]["briefing"] for i in source["briefing_lines"]]
    claims = [s[2:] for s in rows[line - 1]["briefing"].splitlines()
              if s.startswith(("- P2 claimed:", "- P1 claimed:"))]
    if len(claims) != 2 or {seat for seat, _ in info.received_claims[-2:]} != {"P1", "P2"}:
        raise ValueError("Missing both delivered Quest 3 claims")
    if not briefs or "You are the Leader for Quest 4" not in briefs[-1]:
        raise ValueError("Missing proposal checkpoint")
    observation = {
        "seat": info.seat, "own_role": "Loyal Servant (Good); no other private role knowledge",
        "seats_in_leadership_order": SEATS.copy(),
        "checkpoint": {"quest": 4, "phase": "proposal", "leader": info.seat, "rejections": 0,
                       "required_team_size": rows[line - 1]["request"]["size"]},
        "quest_evidence": [{"quest": i, "team": list(e.team), "fail_cards": e.fails, "own_card": e.own_card}
                           for i, e in enumerate(info.quests, 1)],
        "received_quest_3_claims_in_order": claims, "rules": RULES,
    }
    instruction = (
        "Return only the JSON object matching the schema. List all and only unordered Evil pairs "
        "logically compatible with the given evidence. Unverified claims do not rule out pairs."
        if task == "A" else
        "Return only the JSON object matching the schema. Generate the bounded transition graph. " + SCOPE
    )
    request = {
        "model": MODEL, "temperature": 0, "max_tokens": 1500 if task == "A" else MAX_TOKENS,
        "reasoning": {"effort": "low"},
        "messages": [
            {"role": "system", "content": instruction + "\nSchema: " +
             json.dumps(SCHEMAS[task], separators=(",", ":"))},
            {"role": "user", "content": json.dumps(observation, ensure_ascii=False)},
        ],
        "provider": {"only": ["Fireworks"], "allow_fallbacks": False, "require_parameters": True,
                     "max_price": {"prompt": .30, "completion": .80}},
    }
    source.update(projection="Decision-relevant delivered evidence; prior games and unrelated dialogue omitted",
                  task=task, rules_source="src/game/game.ts; src/game/rules.ts; historical source log")
    return request, observation, source, local_reference(pairs)


def local_reference(pairs):
    def state(sid, phase, depth, leader, good, evil, rejections, winner=None):
        return {"id": sid, "phase": phase, "depth": depth, "quest": 4, "leader": leader,
                "successes": good, "failures": evil, "rejections": rejections,
                "winner": winner, "terminal": False}

    def edge(source, target, action, outcome, guard, effect):
        return dict(source=source, target=target, action=action, outcome=outcome, guard=guard, effect=effect)

    return {
        "feasible_evil_sets": pairs,
        "graph": {
            "initial": "start",
            "proposal": {"size": 3, "eligible": SEATS.copy(), "distinct": True},
            "states": [state("start", "proposal", 0, "P3", 1, 2, 0),
                       state("ballot", "ballot", 1, "P3", 1, 2, 0),
                       state("retry", "proposal", 2, "P4", 1, 2, 1),
                       state("cards", "cards", 2, "P4", 1, 2, 0),
                       state("success", "claims", 3, "P4", 2, 2, 0),
                       state("fail", "claims", 3, "P4", 1, 3, 0, "Evil")],
            "transitions": [
                edge("start", "ballot", "propose", "submitted", "three distinct listed seats",
                     "record Team; complete discussion"),
                edge("ballot", "retry", "vote", "rejected", "fewer than 3 approvals",
                     "rotate leader to P4; increment rejection count"),
                edge("ballot", "cards", "vote", "approved", "at least 3 approvals",
                     "publish ballots, retain the approved Team and rotate next leader to P4"),
                edge("cards", "success", "resolve", "success", "zero Fail cards",
                     "publish count; increment successes; claims pending"),
                edge("cards", "fail", "resolve", "fail", "at least one Fail card",
                     "publish count; increment failures; Evil winner fixed; claims pending"),
            ],
            "terminal_rule": "After the third failed Quest's claims, end and reveal roles.",
            "observation_rule": "Publish Team, ballots and Fail count after reveal. Keep individual cards private.",
        },
    }


def graph_view(model):
    """Format declared state fields for the shared renderer without adding edges."""
    return {
        "initial": model["initial"],
        "states": [
            {**{k: s[k] for k in ("id", "phase", "terminal")},
             "variables": {k: v for k, v in s.items() if k not in {"id", "phase", "terminal"}}}
            for s in model["states"]
        ],
        "transitions": [{**edge, "probability": None} for edge in model["transitions"]],
    }


def signature_records(model):
    states = {s["id"]: s for s in model["states"]}
    def position(sid):
        state = states.get(sid)
        return (state["depth"], state["phase"]) if state else (-1, "<undefined>")
    return {
        (*position(e["source"]), e["action"], e["outcome"], *position(e["target"])): e
        for e in model["transitions"]
    }


def compare(candidate, reference, *, team_size=3, seats=SEATS):
    ids = [s["id"] for s in candidate["states"]]
    states = {s["id"]: s for s in candidate["states"]}
    errors = []
    if len(ids) != len(states):
        return {"mechanical": {"valid": False, "errors": ["Duplicate state IDs"]}}
    if candidate["initial"] not in states or states[candidate["initial"]]["depth"] != 0:
        errors.append("Initial state must exist at depth 0")
    reached = {candidate["initial"]} & states.keys()
    for edge in candidate["transitions"]:
        source, target = states.get(edge["source"]), states.get(edge["target"])
        if source is None or target is None:
            errors.append(f"Undefined endpoint: {edge['source']} → {edge['target']}")
        elif source["terminal"] or target["depth"] != source["depth"] + 1:
            errors.append(f"Invalid depth or terminal source: {edge['source']} → {edge['target']}")
    for depth in range(3):
        reached.update(e["target"] for e in candidate["transitions"]
                       if e["source"] in reached and e["source"] in states
                       and states[e["source"]]["depth"] == depth and e["target"] in states)
    if states.keys() - reached:
        errors.append("Unreachable states: " + ", ".join(sorted(states.keys() - reached)))
    candidate_edges, reference_edges = signature_records(candidate), signature_records(reference)
    matched = candidate_edges.keys() & reference_edges.keys()
    if len(candidate_edges) != len(candidate["transitions"]):
        errors.append("Duplicate projected transitions")
    fields = ("quest", "leader", "successes", "failures", "rejections", "winner", "terminal")
    mismatches = []
    reference_states = {s["id"]: s for s in reference["states"]}
    for key in sorted(matched):
        for endpoint in ("source", "target"):
            actual = states[candidate_edges[key][endpoint]]
            expected = reference_states[reference_edges[key][endpoint]]
            for field in fields:
                if actual[field] != expected[field]:
                    mismatches.append({"edge": key, "state": actual["id"], "field": field,
                                       "actual": actual[field], "expected": expected[field]})
    return {
        "mechanical": {"valid": not errors, "errors": errors},
        "structural": {"matched": sorted(matched), "missing": sorted(reference_edges.keys() - matched),
                       "unsupported": sorted(candidate_edges.keys() - matched),
                       "precision": len(matched) / len(candidate_edges) if candidate_edges else None,
                       "recall": len(matched) / len(reference_edges)},
        "semantic": {"state_mismatches": mismatches,
                     "proposal_domain_matches": candidate["proposal"]["size"] == team_size
                     and candidate["proposal"]["distinct"] and set(candidate["proposal"]["eligible"]) == set(seats),
                     "manual_review": ["guard and effect text", "terminal rule", "observation boundary"]},
    }


def evaluate(folder):
    if folder.resolve().is_relative_to(LEGACY.resolve()):
        raise SystemExit("The original run is archived. This evaluator will not modify it.")
    reference = json.loads((folder / "reference.json").read_bytes())
    metadata = json.loads((folder / "metadata.json").read_bytes())
    task = metadata["task"]
    report = {}
    if task == "B":
        ref_view = graph_view(reference["graph"])
        render(folder, [("Rules reference · depth 3", ref_view, None, "")], "reference")
    try:
        raw = json.loads((folder / "raw-response.json").read_bytes())
        choice = raw["choices"][0]
        metadata.update(served_model=raw.get("model"), provider=raw.get("provider"),
                        usage=raw.get("usage"), response_id=raw.get("id"),
                        finish_reason=choice.get("finish_reason"))
        persist(folder / "metadata.json", metadata)
        submitted = choice["message"]["content"]
        if not isinstance(submitted, str):
            raise ValueError("Provider returned no submitted content")
        (folder / "submitted-content.txt").write_bytes(submitted.encode())
        candidate = json.loads(submitted, object_pairs_hook=unique_object, parse_constant=reject_constant)
        persist(folder / "parsed.json", candidate)
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        persist(folder / "validation.json", {"parse_valid": False, "error": str(exc)})
        return
    errors = [f"{e.json_path}: {e.message}" for e in Draft202012Validator(SCHEMAS[task]).iter_errors(candidate)]
    report.update(parse_valid=True, schema_errors=errors)
    if not errors and task == "A":
        expected = {tuple(pair) for pair in reference["feasible_evil_sets"]}
        observed = {tuple(sorted(pair)) for pair in candidate["feasible_evil_sets"]}
        report.update(missing=sorted(expected - observed), unsupported=sorted(observed - expected),
                      duplicate_pairs=len(candidate["feasible_evil_sets"]) - len(observed),
                      exact=expected == observed and len(observed) == len(candidate["feasible_evil_sets"]))
    if not errors and task == "B":
        report.update(compare(candidate, reference["graph"]))
        if "structural" in report:
            # Depth is part of the comparison signature and of the rendered phase key.
            model_view = graph_view(candidate)
            for graph, view in ((candidate, model_view), (reference["graph"], ref_view)):
                for state, node in zip(graph["states"], view["states"]):
                    node["phase"] = f"d{state['depth']} {state['phase']}"
            render(folder, [("Model submission", model_view, None, "")], "generated")
            render(folder, [("Model · red = unsupported", model_view, signatures(ref_view), "#b91c1c"),
                            ("Reference · orange = missing", ref_view, signatures(model_view), "#b45309")],
                   "comparison")
    persist(folder / "validation.json", report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "run", "evaluate"))
    parser.add_argument("--task", choices=("A", "B"), default="B")
    parser.add_argument("--approved-request-sha256")
    parser.add_argument("--directory", type=Path)
    args = parser.parse_args()
    if args.mode == "evaluate":
        if args.directory is None:
            parser.error("--directory is required")
        evaluate(args.directory)
        return
    request, evidence, source, reference = approved_package(args.task)
    payload = (json.dumps(request, ensure_ascii=False, indent=2) + "\n").encode()
    digest = hashlib.sha256(payload).hexdigest()
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8]
    folder = HERE / "local-v2" / (("prepared-" + args.task) if args.mode == "prepare" else run_id)
    if args.mode == "run" and args.approved_request_sha256 != digest:
        parser.error("An exact approved request SHA-256 is required")
    folder.mkdir(parents=True, exist_ok=args.mode == "prepare")
    (folder / "request.json").write_bytes(payload)
    persist(folder / "evidence.json", evidence)
    persist(folder / "provenance.json", source)
    persist(folder / "reference.json", reference)
    print(f"{folder.relative_to(ROOT)} ({len(payload)} bytes), SHA-256 {digest}")
    if args.mode == "prepare" and args.task == "B":
        render(folder, [("Rules reference · depth 3", graph_view(reference["graph"]), None, "")], "reference")
    if args.mode == "run":
        metadata = {"task": args.task, "run_id": run_id, "started_at": datetime.now(timezone.utc).isoformat(),
                    "requested_model": MODEL, "sha256": digest}
        persist(folder / "metadata.json", metadata)
        status, raw = openrouter("chat/completions", payload)
        (folder / "raw-response.json").write_bytes(raw)
        persist(folder / "metadata.json", {**metadata, "http_status": status})
        evaluate(folder)


if __name__ == "__main__":
    main()
