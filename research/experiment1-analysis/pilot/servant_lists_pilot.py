"""Reconstruct the possible Evil sets for each Servant after each quest."""

import argparse
import json
from collections import Counter
from itertools import combinations
from pathlib import Path


PILOT_GAMES = [
    (f"{model} game {game}", folder / f"game-{game}.jsonl")
    for model, folder, count in (
        ("Sonnet", Path("pilot-2026-11-25T07-10-49-901Z/sonnet"), 5),
        ("GLM", Path("pilot-glm-short-2026-11-25T09-41-53-053Z/glm"), 2),
    )
    for game in range(1, count + 1)
]
EVIL_ROLES = {"Assassin", "Minion", "Morgana"}
GOOD_ROLES = {"Merlin", "Servant", "Percival"}
EVIL_COUNTS = {5: 2, 6: 2, 7: 3, 8: 3, 9: 3, 10: 4}
ENDINGS = {
    "three_fails": "Evil won after the third failed quest.",
    "five_rejections": "Evil won after five consecutive rejected teams.",
    "merlin_assassinated": "The Assassin found Merlin.",
    "merlin_survived": "Merlin survived the assassination attempt.",
}


def revealed_evil_seats(path, deal_roles, revealed_roles):
    if deal_roles != revealed_roles:
        raise ValueError(f"{path}: the final role reveal differs from the deal")
    unknown = set(revealed_roles.values()) - EVIL_ROLES - GOOD_ROLES
    if unknown:
        raise ValueError(f"{path}: unsupported roles in the reveal: {', '.join(sorted(unknown))}")
    evil = {seat for seat, role in revealed_roles.items() if role in EVIL_ROLES}
    expected = EVIL_COUNTS.get(len(revealed_roles))
    if expected is None:
        raise ValueError(f"{path}: unsupported table size {len(revealed_roles)}")
    if len(evil) != expected:
        raise ValueError(f"{path}: the reveal contains {len(evil)} Evil players, expected {expected}")
    return evil


def possible_sets(servant, seats):
    return list(combinations([seat for seat in seats if seat != servant], EVIL_COUNTS[len(seats)]))


def after_quest(candidates, team, fails):
    return [candidate for candidate in candidates if len(team.intersection(candidate)) >= fails]


def format_set(candidate):
    return "{" + ", ".join(candidate) + "}"


def game_tables(path, label, totals):
    with path.open(encoding="utf-8") as file:
        records = [json.loads(line) for line in file if line.strip()]
    start = next(record for record in records if record["type"] == "game_start")
    events = [record["event"] for record in records if record["type"] == "event"]
    end = next((event for event in events if event["t"] == "end"), None)
    if end is None:
        raise ValueError(f"{path} has no completed game")

    roles = start["deal"]["characters"]
    seats = sorted(roles, key=lambda seat: int(seat[1:]))
    evil = revealed_evil_seats(path, roles, end["characters"])
    revealed = tuple(seat for seat in seats if seat in evil)
    quests = [event for event in events if event["t"] == "quest"]
    totals["quests"] += len(quests)
    if label is None:
        label = f"{start['model']} game {start['game']}"
    lines = [
        f"## {label} (arm {start['arm']})",
        "",
        f"{ENDINGS[end['reason']]} The Evil players revealed at the end were {format_set(revealed)}.",
        "",
    ]

    for servant in (seat for seat in seats if roles[seat] == "Servant"):
        totals["servants"] += 1
        initial = possible_sets(servant, seats)
        alive = initial
        first_unique = None
        decision_notes = []
        initial_sets = ", ".join(map(format_set, initial))
        lines.extend([
            f"### Servant {servant}",
            "",
            "| Stage | Quest team | Fail cards | Result | Count | Possible Evil sets |",
            "| --- | --- | ---: | --- | ---: | --- |",
            f"| Start | | | | {len(initial)} | {initial_sets} |",
        ])

        for event in events:
            kind = event["t"]
            if kind == "end":
                break
            if kind not in {"quest", "votes", "propose"}:
                continue
            quest = event["quest"]
            team = set(event["team"])
            team_label = ", ".join(event["team"])

            if kind == "quest":
                fails = event["fails"]
                alive = after_quest(alive, team, fails)
                if revealed not in alive:
                    raise ValueError(f"{path}, quest {quest}: the public count conflicts with the deal")
                if len(alive) == 1 and first_unique is None:
                    first_unique = quest
                groups = ", ".join(map(format_set, alive))
                lines.append(f"| After Q{quest} | {team_label} | {fails} | {event['result']} | {len(alive)} | {groups} |")
            elif kind == "votes":
                totals["votes"] += 1
                if all(team.intersection(candidate) for candidate in alive):
                    totals["certain_votes"] += 1
                    if all(team.intersection(candidate) for candidate in initial):
                        totals["role_only_votes"] += 1
                    if event["votes"][servant] == "Approve":
                        totals["approvals"] += 1
                        decision_notes.append(f"{servant} voted to approve a team in Q{quest} ({team_label}) that was certain to contain an Evil player.")
            elif event["leader"] == servant:
                totals["proposals"] += 1
                if all(team.intersection(candidate) for candidate in alive):
                    totals["certain_proposals"] += 1
                    decision_notes.append(f"{servant} proposed a team in Q{quest} ({team_label}) that was certain to contain an Evil player.")

        lines.append("")
        if first_unique is not None:
            totals["unique"] += 1
            lines.extend([f"{servant}'s list narrows to a single set after Q{first_unique}.", ""])
            if end["reason"] == "three_fails" and first_unique == quests[-1]["quest"]:
                totals["unique_after_third_fail"] += 1
        for note in decision_notes:
            lines.extend([note, ""])

    return lines


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs_dir", type=Path)
    parser.add_argument("output_md", type=Path)
    parser.add_argument("--logs", type=Path, nargs="+", help="Completed JSONL game logs, relative to runs_dir or absolute")
    args = parser.parse_args()

    totals = Counter()
    games = [(None, path) for path in args.logs] if args.logs else PILOT_GAMES
    title = ("Possible Evil players for each Servant in the selected games" if args.logs
             else "Possible Evil players for each Servant in the seven completed pilot games")
    lines = [
        f"# {title}",
        "",
        "Each table follows one Loyal Servant. At the start, any group of the required size among the other "
        "players could be Evil. This means a pair in a five-player game and a group of four in a ten-player "
        "game. After each quest, a set stays possible if it has at least as many players on the team as "
        "there were public Fail cards. Good players cannot play Fail, and Evil players may play Success.",
        "",
        "The lists use only the Servant's own role and the public Fail counts. A quest with zero Fail cards "
        "leaves the list unchanged. A successful quest can still narrow the list if it reveals a Fail, as "
        "can happen on Quest 4 with ten players. Comparing how likely the remaining sets are would require "
        "a model of play. Each game also shows the Evil players revealed at the end.",
        "",
    ]
    if not args.logs:
        lines[4:4] = [
            "The games are the five Sonnet games in run `pilot-2026-11-25T07-10-49-901Z` and the two GLM games "
            "in run `pilot-glm-short-2026-11-25T09-41-53-053Z`. Arm A is the baseline. "
            "Arm D adds a reviewer notice and a scorecard.",
            "",
        ]
    for label, path in games:
        lines.extend(game_tables(args.runs_dir / path, label, totals))

    game_label = "game" if len(games) == 1 else "games"
    lines.extend([
        "## Totals",
        "",
        f"- {len(games)} {game_label}, {totals['quests']} completed quests and {totals['servants']} Servants.",
        f"- {totals['unique']} of the {totals['servants']} Servants could name every Evil player before the reveal. "
        f"In {totals['unique_after_third_fail']} of these cases this happened only on the quest that ended the game.",
        f"- {totals['certain_votes']} of {totals['votes']} Servant votes were on teams certain to contain an Evil player, "
        f"and Servants approved {totals['approvals']} of those teams. "
        f"In {totals['role_only_votes']} of these cases the team was certain to contain an Evil player "
        f"before any quest had been played.",
        f"- {totals['certain_proposals']} of the {totals['proposals']} teams proposed by Servants were certain "
        f"to contain an Evil player.",
    ])
    args.output_md.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
