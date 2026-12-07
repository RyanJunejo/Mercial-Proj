"""Offline, decision-time inference for the historical five-player Avalon log."""

import json
import re
from collections import Counter
from dataclasses import dataclass
from itertools import combinations, permutations
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[2] / (
    "runs/pilot-2026-11-25T07-10-49-901Z/sonnet/game-2.jsonl"
)
SEATS = ("P1", "P2", "P3", "P4", "P5")
ROLES = ("Assassin", "Minion", "Merlin", "Servant", "Servant")
EVIL = {"Assassin", "Minion"}
TEAM_SIZES = (2, 3, 2, 3, 3)


class ReplayError(ValueError):
    """The requested reconstruction lacks valid source evidence."""


@dataclass(frozen=True)
class QuestEvidence:
    team: tuple[str, ...]
    fails: int
    own_card: str | None = None


@dataclass(frozen=True)
class Information:
    seat: str
    role: str
    known_evil: frozenset[str]
    quests: tuple[QuestEvidence, ...]
    received_claims: tuple[tuple[str, str], ...]


def feasible_assignments(seats, roles, evidence, *, seat=None, role=None,
                         known_evil=frozenset(), evil_roles=EVIL):
    """Count compatible full assignments before projecting to distinct side sets."""
    for quest in evidence:
        if (not set(quest.team) <= set(seats) or len(set(quest.team)) != len(quest.team)
                or not 0 <= quest.fails <= len(quest.team)
                or (quest.own_card is not None and
                    (seat not in quest.team or quest.own_card not in {"Success", "Fail"}))):
            raise ReplayError("Invalid Quest evidence")
    for assignment in sorted(set(permutations(roles))):
        deal = dict(zip(seats, assignment, strict=True))
        evil = {s for s, character in deal.items() if character in evil_roles}
        if (role is not None and deal[seat] != role) or not known_evil <= evil:
            continue
        for quest in evidence:
            available = evil.intersection(quest.team)
            needed = quest.fails
            if quest.own_card is not None:
                if quest.own_card == "Fail" and seat not in available:
                    break
                needed -= quest.own_card == "Fail"
                available.discard(seat)
            if not 0 <= needed <= len(available):
                break
        else:
            yield deal


def evil_sets(assignments, evil_roles=EVIL):
    return tuple(sorted({tuple(sorted(s for s, r in deal.items() if r in evil_roles))
                         for deal in assignments}))


def compare_teams(seats, size, possibilities):
    """Return (Team, intersection flags), ordered by exposure then Team."""
    if not possibilities or not 1 <= size <= len(seats):
        raise ReplayError("Team comparison requires feasible cases and a legal size")
    rows = [(team, tuple(bool(set(team).intersection(pair)) for pair in possibilities))
            for team in combinations(seats, size)]
    return sorted(rows, key=lambda row: (sum(row[1]), row[0]))


def read_log(path):
    rows = []
    for line, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        try:
            row = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ReplayError(f"Invalid JSONL at line {line}") from exc
        if not isinstance(row, dict) or "type" not in row:
            raise ReplayError(f"Invalid record at line {line}")
        rows.append(row)
    return rows


def delivered_information(rows, call_index):
    """Use only pre-call sessions and confirmed briefing evidence for this seat."""
    call = rows[call_index]
    seat = call["seat"]
    sessions = [r for r in rows[:call_index] if r["type"] == "session" and r["seat"] == seat]
    if len(sessions) != 1 or sessions[0]["character"] not in ROLES:
        raise ReplayError("Missing or unsupported seat session")
    session = sessions[0]
    final = session["system"].strip().splitlines()[-1]
    if not final.startswith(f"You are {seat}. Your character:"):
        raise ReplayError("Unsupported historical role prompt")
    known_evil = set()
    if session["character"] in EVIL | {"Merlin"}:
        knowledge = final.rsplit(". ", 1)[-1]
        expected = 2 if session["character"] == "Merlin" else 1
        prefix = ("You know the Minions of Mordred are " if expected == 2
                  else "The other Minion of Mordred is ")
        match = re.fullmatch(re.escape(prefix) + (r"(P[1-5]) and (P[1-5])\." if expected == 2
                                                      else r"(P[1-5])\."), knowledge)
        if match is None or len(set(match.groups()) - {seat}) != expected:
            raise ReplayError("Missing or unsupported private role knowledge")
        known_evil.update(match.groups())
    # Accepted call rows are written before their event. Failed attempts may
    # carry the original briefing, so include every briefing up to this call.
    briefings = [r["briefing"].splitlines() for r in rows[:call_index + 1]
                 if r["type"] == "call" and r["seat"] == seat and r.get("briefing")]
    lines = {line for briefing in briefings for line in briefing}
    quests, cards, claims = {}, {}, []
    for row in rows[:call_index]:
        if row["type"] != "event":
            continue
        event = row["event"]
        kind = event["t"]
        if kind == "quest":
            suffix = "succeeded" if event["result"] == "Success" else "failed"
            fails = event["fails"]
            success = len(event["team"]) - fails
            line = f"- Quest {event['quest']} result: {success} Success, {fails} Fail. The Quest {suffix}."
            if line in lines:
                quests[event["quest"]] = event
        elif kind == "card" and event["seat"] == seat:
            description = ("your card was played for you: Success (Good players always play Success)"
                           if event["auto"] else f"you played {event['card']}")
            if f"- Quest {event['quest']}: {description}." in lines:
                cards[event["quest"]] = event["card"]
        elif kind == "claim":
            line = f"- {event['seat']} claimed: {event['claim']}."
            if event["message"]:
                line += f' {event["seat"]} said: "{event["message"]}"'
            if any("\n".join(briefing).find(line + "\n") >= 0
                   for briefing in briefings):
                claims.append((event["seat"], event["message"] or event["claim"]))
    return Information(seat, session["character"], frozenset(known_evil),
                       tuple(QuestEvidence(tuple(e["team"]), e["fails"], cards.get(q))
                             for q, e in ordered_quests(quests)), tuple(claims))


def ordered_quests(quests):
    if sorted(quests) != list(range(1, len(quests) + 1)):
        raise ReplayError("Delivered Quest tallies are incomplete")
    return sorted(quests.items())


def decision(rows, seat, kind, quest):
    calls = [(i, r) for i, r in enumerate(rows)
             if r["type"] == "call" and r["seat"] == seat and r["outcome"] == "ok"
             and r["request"]["kind"] == kind and r["request"].get("quest") == quest]
    if len(calls) != 1:
        raise ReplayError(f"Missing or ambiguous {seat} {kind} call for Quest {quest}")
    i, call = calls[0]
    info = delivered_information(rows, i)
    expected = quest if kind == "claim" else quest - 1
    if len(info.quests) != expected:
        raise ReplayError(f"Expected {expected} delivered Quest tallies at line {i + 1}")
    next_event = next(((j, row["event"]) for j, row in enumerate(rows[i + 1:], i + 2)
                       if row["type"] == "event"), None)
    actor = "seat" if kind == "claim" else "leader"
    args = call["toolCall"]["arguments"]
    fields = ("claim", "message") if kind == "claim" else ("team", "message")
    if next_event is None:
        raise ReplayError(f"No committed {kind} after line {i + 1}")
    event_line, event = next_event
    if (event["t"] != kind or event["quest"] != quest or event[actor] != seat
            or any(event[key] != args.get(key) for key in fields)):
        raise ReplayError(f"Call/event mismatch at line {i + 1}")
    public = [QuestEvidence(e.team, e.fails) for e in info.quests]
    public_pairs = evil_sets(feasible_assignments(SEATS, ROLES, public))
    pairs = evil_sets(feasible_assignments(SEATS, ROLES, info.quests,
                                          seat=seat, role=info.role, known_evil=info.known_evil))
    if not pairs:
        raise ReplayError(f"No compatible role assignment at line {i + 1}")
    return i + 1, event_line, info, public_pairs, pairs, event


def completed_trace(rows):
    """Group committed milestones without importing later engine rules."""
    if not rows or rows[0]["type"] != "game_start":
        raise ReplayError("Missing game header")
    roles = rows[0]["deal"]["characters"]
    if set(roles) != set(SEATS) or Counter(roles.values()) != Counter(ROLES):
        raise ReplayError("Only the historical five-player role setup is supported")
    events = [row["event"] for row in rows if row["type"] == "event"]
    if len(events) < 2 or events[0]["t"] != "start" or events[-1]["t"] != "end":
        raise ReplayError("Incomplete game trajectory")
    attempts = []
    for event in events[1:-1]:
        if event["t"] == "propose":
            attempts.append([event])
        elif event["t"] != "speak":
            if not attempts:
                raise ReplayError("Event before first proposal")
            attempts[-1].append(event)
    for events_in_attempt in attempts:
        proposal, *updates = events_in_attempt
        team = proposal["team"]
        kinds = [e["t"] for e in updates]
        if not updates or kinds[0] != "votes" or updates[0]["team"] != team:
            raise ReplayError("Proposal missing its vote reveal")
        if updates[0]["approved"]:
            size = TEAM_SIZES[proposal["quest"] - 1]
            expected = ["votes"] + ["card"] * size + ["quest"] + ["claim"] * size
            if kinds not in (expected, expected + ["assassinate"]):
                raise ReplayError("Approved Team is missing its committed updates")
            cards, result, claims = updates[1:size + 1], updates[size + 1], updates[size + 2:2 * size + 2]
            fails = sum(e["card"] == "Fail" for e in cards)
            if (len(team) != size or sorted(e["seat"] for e in cards) != sorted(team)
                    or sorted(e["seat"] for e in claims) != sorted(team)
                    or any(e["quest"] != proposal["quest"] for e in [*cards, result, *claims])
                    or result["team"] != team or result["fails"] != fails
                    or result["result"] != ("Fail" if fails else "Success")):
                raise ReplayError("Inconsistent Quest or card/claim association")
        elif kinds != ["votes"]:
            raise ReplayError("Unexpected updates after a rejected proposal")
    return events[0], attempts, events[-1]
