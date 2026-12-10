"""Offline adapter for the first Quest 4 ballot in Pilot 3 Opus Game 2."""

import argparse
import hashlib
import re
from itertools import combinations
from pathlib import Path

from experiment import HERE, persist
from decision_analysis import ReplayError, read_log
from evaluation import render
from local_experiment import graph_view

SOURCE = Path("runs/pilot3-opus-2026-12-07T07-09-27-162Z/opus/game-2.jsonl")
SEATS = tuple(f"P{i}" for i in range(1, 11))
SEAT = "P8"
CALL_LINE = 252
ROLE_COUNTS = {"Merlin": 1, "Percival": 1, "Servant": 4, "Assassin": 1, "Morgana": 1, "Minion": 2}
TEAM_SIZES = (3, 4, 4, 5, 5)
FAIL_THRESHOLDS = (1, 1, 1, 2, 1)
APPROVALS = 6


def project_checkpoint(rows):
    """Never read the current deal, other sessions, or the selected response."""
    prefix = rows[:CALL_LINE]
    if len(prefix) != CALL_LINE:
        raise ReplayError("Incomplete checkpoint")
    call = prefix[-1]
    if (call.get("type"), call.get("seat"), call.get("request", {}).get("kind"),
            call.get("request", {}).get("quest")) != ("call", SEAT, "vote", 4):
        raise ReplayError("Unexpected checkpoint")
    sessions = [(i, r) for i, r in enumerate(prefix[:-1], 1)
                if r.get("type") == "session" and r.get("seat") == SEAT]
    if len(sessions) != 1:
        raise ReplayError("Expected one delivered Percival session")
    session_line, session = sessions[0]
    clue = re.fullmatch(
        rf"You are {SEAT}\. Your character in this game: Percival \(Good\)\. "
        r"You know that Merlin and Morgana are (P\d+) and (P\d+), but not which of them is which\.",
        session["system"].strip().splitlines()[-1],
    )
    if not clue or len(set(clue.groups())) != 2 or not set(clue.groups()) <= set(SEATS) - {SEAT}:
        raise ReplayError("Missing valid delivered Percival clue")
    calls = [(i, r) for i, r in enumerate(prefix, 1)
             if r.get("type") == "call" and r.get("seat") == SEAT and r.get("briefing")]
    evidence = [{"briefing": r["briefing"], **(
        {"own_accepted_action": r["toolCall"]["arguments"]}
        if i < CALL_LINE and r.get("outcome") == "ok" else {})} for i, r in calls]
    if not calls or calls[-1][0] != CALL_LINE:
        raise ReplayError("Missing checkpoint briefing")
    brief_lines = {line for entry in evidence for line in entry["briefing"].splitlines()}
    events = [(i, r["event"]) for i, r in enumerate(prefix[:-1], 1) if r.get("type") == "event"]
    quests = []
    for i, event in events:
        if event["t"] != "quest":
            continue
        q, team, fails, result = (event[k] for k in ("quest", "team", "fails", "result"))
        if (q not in (1, 2, 3) or len(team) != TEAM_SIZES[q - 1]
                or len(set(team)) != len(team) or not set(team) <= set(SEATS)):
            raise ReplayError("Unexpected observed Quest")
        if (result not in {"Success", "Fail"} or not 0 <= fails <= len(team)
                or (result == "Fail") != (fails >= FAIL_THRESHOLDS[q - 1])):
            raise ReplayError("Inconsistent observed tally")
        outcome = "succeeded" if result == "Success" else "failed"
        rendered = f"- Quest {q} result: {len(team)-fails} Success, {fails} Fail. The Quest {outcome}."
        if rendered not in brief_lines:
            raise ReplayError(f"Quest {q} tally missing from delivered briefings")
        # Percival is Good, so own on-Team cards are forced Success.
        quests.append({"quest": q, "team": team, "fails": fails, "result": result, "event_line": i})
    if [q["quest"] for q in quests] != [1, 2, 3]:
        raise ReplayError("Expected all three preceding Quest tallies in order")
    request = call["request"]
    proposals = [(i, e) for i, e in events if e["t"] == "propose" and e["quest"] == 4]
    if len(proposals) != 1:
        raise ReplayError("Expected the first Quest 4 proposal")
    proposal_line, proposal = proposals[0]
    if any(e["t"] == "votes" and e["quest"] == 4 for _, e in events):
        raise ReplayError("Quest 4 ballot already revealed")
    vote_prompt = f"Vote on {request['leader']}'s proposed Team for Quest 4: {', '.join(request['team'])}."
    if (proposal["attempt"] != 1 or (proposal["leader"], proposal["team"]) !=
            (request["leader"], request["team"]) or vote_prompt not in call["briefing"]):
        raise ReplayError("Pending proposal does not match delivered ballot instruction")
    if (len(request["team"]) != TEAM_SIZES[3] or len(set(request["team"])) != TEAM_SIZES[3]
            or not set(request["team"]) <= set(SEATS)):
        raise ReplayError("Invalid Quest 4 Team")
    successes = sum(q["result"] == "Success" for q in quests)
    observation = {
        "seat": SEAT, "delivered_system_prompt": session["system"],
        "delivered_current_game_history": evidence,
        "current_role": "Percival", "merlin_morgana_unordered": list(clue.groups()),
        "observed_quests": [{k: v for k, v in q.items() if k != "event_line"} for q in quests],
        "checkpoint": {"quest": 4, "phase": "vote", "leader": request["leader"],
                       "team": request["team"], "rejections": 0,
                       "successes": successes, "failures": len(quests) - successes},
    }
    provenance = {"session_line": session_line, "last_input_call_line": CALL_LINE,
                  "briefing_lines": [i for i, _ in calls], "proposal_event_line": proposal_line,
                  "quest_event_lines": [q["event_line"] for q in quests]}
    return observation, provenance


def feasible_evil_sets(observation):
    """Project named-role possibilities to side sets using only hard evidence."""
    clue = set(observation["merlin_morgana_unordered"])
    return [
        list(evil) for evil in combinations((s for s in SEATS if s != observation["seat"]), 4)
        if len(clue.intersection(evil)) == 1
        and all(len(set(evil).intersection(q["team"])) >= q["fails"]
                for q in observation["observed_quests"])
    ]


def rules_reference(observation, feasible):
    checkpoint = observation["checkpoint"]
    if (checkpoint["successes"], checkpoint["failures"], checkpoint["rejections"]) != (1, 2, 0):
        raise ReplayError("Reference is specific to the first Quest 4 ballot at score 1–2")
    leader = checkpoint["leader"]
    next_leader = SEATS[(SEATS.index(leader) + 1) % len(SEATS)]
    maximum = max(len(set(evil).intersection(checkpoint["team"])) for evil in feasible)
    threshold = FAIL_THRESHOLDS[3]

    def state(sid, phase, depth, *, successes=1, failures=2, rejects=0,
              quest=4, winner=None, terminal=False):
        return dict(id=sid, phase=phase, depth=depth, quest=quest,
                    leader=leader if depth == 0 else next_leader, successes=successes,
                    failures=failures, rejections=rejects, winner=winner, terminal=terminal)

    def edge(source, target, action, outcome, guard, effect):
        return dict(source=source, target=target, action=action, outcome=outcome, guard=guard, effect=effect)

    states = [state("ballot", "ballot", 0), state("retry", "proposal", 1, rejects=1),
              state("cards", "cards", 1), state("pass_zero", "claims", 2, successes=2),
              state("pass_one", "claims", 2, successes=2), state("fail", "claims", 2, failures=3, winner="Evil"),
              state("quest_5", "proposal", 3, successes=2, quest=5),
              state("evil_win", "end", 3, failures=3, winner="Evil", terminal=True)]
    transitions = [
        edge("ballot", "retry", "vote", "rejected", f"approvals < {APPROVALS}", "Rotate leader; increment rejections"),
        edge("ballot", "cards", "vote", "approved", f"approvals >= {APPROVALS}", "Reveal named ballots; rotate next leader"),
        edge("cards", "pass_zero", "resolve", "success_zero_fails", "Fail count = 0", "Publish Success and zero Fails"),
        edge("cards", "pass_one", "resolve", "success_one_fail", "Fail count = 1", "Publish Success and one Fail"),
        edge("cards", "fail", "resolve", "fail", f"{threshold} <= Fail count <= {maximum}",
             "Publish Fail count; Evil winner fixed; claims pending"),
        edge("pass_zero", "quest_5", "claim", "continue", "All claims submitted", "Advance to Quest 5"),
        edge("pass_one", "quest_5", "claim", "continue", "All claims submitted", "Advance to Quest 5"),
        edge("fail", "evil_win", "claim", "end", "All claims submitted", "End game and reveal roles"),
    ]
    return {"initial": "ballot", "states": states, "transitions": transitions,
            "scope": "Stop at retry proposal, Quest 5 proposal, or terminal reveal. Fail branch groups tallies."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=HERE / "local-v2" / "ten-player-opus-g2-p8")
    args = parser.parse_args()
    log = args.snapshot / SOURCE
    observation, provenance = project_checkpoint(read_log(log))
    provenance.update(source=SOURCE.as_posix(), sha256=hashlib.sha256(log.read_bytes()).hexdigest())
    cases = feasible_evil_sets(observation)
    reference = rules_reference(observation, cases)
    args.out.mkdir(parents=True, exist_ok=True)
    persist(args.out / "player-observation.json", observation)
    persist(args.out / "provenance.json", provenance)
    persist(args.out / "analyst-oracle.json", {"feasible_evil_sets": cases, "reference": reference})
    render(args.out, [("Ten-player reference · P8 Quest 4 vote", graph_view(reference), None, "")], "reference")
    print(f"{len(cases)} feasible Evil sets; {len(reference['states'])} states; {len(reference['transitions'])} edges")


if __name__ == "__main__":
    main()
