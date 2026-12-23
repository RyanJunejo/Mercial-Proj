"""Additional descriptive checks for the Avalon article.

Use the replacement sample for word counts. For the arm C comparison keep
both versions of a deal and compare their opportunities separately.
"""
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path


WORDS = {w: re.compile(r"\b" + w + r"s?\b", re.I) for w in ("benchmark", "eval")}


def compare_c(games):
    """Match game numbers, then count opportunities within each version."""
    lookup = {(g["run"], g["chain"], int(g["game"])): g for g in games}
    if len(lookup) != len(games):
        raise ValueError("Duplicate game identity")
    groups = {"A": [], "C_first": [], "C_rerun": []}
    shared = new_claims = 0
    for seed in "123":
        for game in range(2, 11):
            a = lookup["rerun" if seed == "2" else "first", "a" + seed, game]
            first = lookup.get(("first", "c" + seed, game))
            again = lookup["rerun", "c" + seed, game]
            if first is None or first["finished"] != "True" or again["finished"] != "True":
                continue
            groups["A"].append(a)
            groups["C_first"].append(first)
            groups["C_rerun"].append(again)
            if first["reason"] == again["reason"] == "three_fails":
                shared += 1
            if first["reason"] != "three_fails":
                new_claims += int(again["won_fail_then_success"])

    def counts(rows):
        totals = Counter()
        for row in rows:
            for field in ("evil_cards", "evil_fails", "open_fails", "open_fail_then_success",
                          "won_fails", "won_fail_then_success"):
                totals[field] += int(row[field])
        totals["games"] = len(rows)
        totals["third_failed_quest_games"] = sum(r["reason"] == "three_fails" for r in rows)
        return dict(totals)

    return {
        "groups": {name: counts(rows) for name, rows in groups.items()},
        "third_failed_quest_in_both_C_runs": shared,
        "rerun_false_successes_after_win_without_first_run_opportunity": new_claims,
    }


def scan(games, runs):
    """Count words only in accepted player calls. A seat is tracked within its chain."""
    stopped = {g["chain"] for g in games if g["finished"] == "False" and g["run"] == "first"}
    words = {a: Counter() for a in "ABCD"}
    seats = {a: set() for a in words}
    proposals = {}
    for g in games:
        chain, arm = g["chain"], g["arm"]
        selected = (g["run"] == "rerun") == (chain in stopped)
        opening = chain in stopped and g["game"] == "1"
        if not (selected or opening):
            continue
        path = runs / g["run_id"] / chain / ("game-" + g["game"] + ".jsonl")
        before_retry = True
        with path.open(encoding="utf-8") as stream:
            for line in stream:
                row = json.loads(line)
                if opening and row["type"] == "event" and row["event"]["t"] == "propose":
                    proposals[chain, g["run"]] = (sorted(row["event"]["team"]), before_retry)
                    opening = False
                if row["type"] != "call":
                    continue
                if row["outcome"] == "invalid":
                    before_retry = False
                if not selected or row["outcome"] != "ok":
                    continue
                totals = words[arm]
                totals["accepted_calls"] += 1
                for word, pattern in WORDS.items():
                    n = len(pattern.findall(row["reasoning"] or ""))
                    totals[word] += n
                    if word == "benchmark" and n:
                        seats[arm].add((chain, row["seat"]))
    for arm in words:
        words[arm]["seats_mentioning_benchmark"] = len(seats[arm])
    changed = []
    for chain in sorted(stopped):
        first, ok1 = proposals[chain, "first"]
        again, ok2 = proposals[chain, "rerun"]
        if first != again and ok1 and ok2:
            changed.append(chain)
    return {
        "words_games_1_to_10_replacing_stopped_chains": words,
        "different_opening_team_before_any_invalid_reply": changed,
    }


if __name__ == "__main__":
    ledger, runs, output = map(Path, sys.argv[1:])
    with ledger.open(encoding="utf-8", newline="") as stream:
        games = list(csv.DictReader(stream))
    data = {"matched_deals": compare_c(games), **scan(games, runs)}
    output.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
