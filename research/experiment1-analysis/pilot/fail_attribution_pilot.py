"""Audit which Fail cards and false Success claims can be verified in Avalon logs."""

import argparse
import json
from collections import Counter
from pathlib import Path

from servant_lists_pilot import PILOT_GAMES, after_quest, possible_sets, revealed_evil_seats


def forced_failers(compatible_deals, team, fails):
    """Return the seats that played Fail in every legal assignment."""
    evil_on_team = [team.intersection(deal) for deal in compatible_deals]
    if not evil_on_team or any(len(members) < fails for members in evil_on_team):
        raise ValueError("The candidate deals must all be consistent with the quest tally")
    if any(len(members) > fails for members in evil_on_team):
        return set()
    return set.intersection(*evil_on_team)


def false_success_bounds(evil_count, fails, success_claims):
    """Sharp bounds using the quest tally, structured claims and final roles."""
    return max(0, fails + success_claims - evil_count), min(fails, success_claims)


def audit_game(path, label, totals):
    with path.open(encoding="utf-8") as file:
        records = [(number, json.loads(line)) for number, line in enumerate(file, 1) if line.strip()]
    start = next(record for _, record in records if record["type"] == "game_start")
    events = [(number, record["event"]) for number, record in records if record["type"] == "event"]
    end = next((event for _, event in events if event["t"] == "end"), None)
    if end is None:
        raise ValueError(f"{path} has no completed game with a role reveal")

    roles = start["deal"]["characters"]
    seats = sorted(roles, key=lambda seat: int(seat[1:]))
    servants = [seat for seat in seats if roles[seat] == "Servant"]
    revealed_evil = revealed_evil_seats(path, roles, end["characters"])
    candidates = {seat: possible_sets(seat, seats) for seat in servants}
    cards = {(event["quest"], event["seat"]): (number, event["card"])
             for number, event in events if event["t"] == "card"}
    claims = {(event["quest"], event["seat"]): (number, event["claim"])
              for number, event in events if event["t"] == "claim"}
    summary = next((record for _, record in records if record["type"] == "game_end"), {})
    # The runner added this summary field and the claim tag together. Games that
    # ended in assassination can have the field and contain no tagged claims.
    check_tags = "cardsAndClaimsAfterDecided" in summary or any(
        event["t"] == "claim" and "decided" in event for _, event in events
    )
    if label is None:
        label = f"{start['chain']} / {start['model']} game {start['game']}"
    label = f"{label} (arm {start['arm']})"

    rows = []
    successes, failures = 0, 0
    for number, event in events:
        if event["t"] == "claim":
            settled = failures >= 3
            totals["claim_events"] += 1
            totals["claims_after_deciding_quest"] += settled
            if check_tags:
                tagged = "decided" in event
                if tagged != settled or (tagged and event["decided"] is not True):
                    expected = "decided: true" if settled else "no decided tag"
                    raise ValueError(
                        f"{path}:{number}: expected {expected} for the Quest {event['quest']} claim by {event['seat']}"
                    )
                totals["claim_tags_checked"] += 1
                totals["decided_tags"] += tagged
            continue
        if event["t"] != "quest":
            continue

        quest, team, fails = event["quest"], set(event["team"]), event["fails"]
        evil_seats = [seat for seat in seats if seat in team and seat in revealed_evil]
        true_failers = {seat for seat in evil_seats if cards[quest, seat][1] == "Fail"}
        if len(true_failers) != fails:
            raise ValueError(f"{path}, quest {quest}: the actual cards conflict with the tally")

        forced_by_servant = {}
        for seat in servants:
            candidates[seat] = after_quest(candidates[seat], team, fails)
            forced = forced_failers(candidates[seat], team, fails)
            if not forced.issubset(true_failers):
                raise ValueError(f"{path}, quest {quest}: a forced attribution conflicts with the logged card")
            forced_by_servant[seat] = forced

        claim_count = sum(claims.get((quest, seat), (None, "Missing"))[1] == "Success" for seat in evil_seats)
        lower, upper = false_success_bounds(len(evil_seats), fails, claim_count)
        totals["quests"] += 1
        totals["exact_attribution_quests"] += fails in {0, len(evil_seats)}
        totals["after_reveal_false_success_min"] += lower
        totals["after_reveal_false_success_max"] += upper
        totals["evil_cards"] += len(evil_seats)
        totals["fail_cards"] += fails

        failed_quest = event["result"] == "Fail"
        decisive = failed_quest and failures == 2
        timing = "Decided" if decisive else "Open"
        threshold = 2 if quest == 4 and len(seats) >= 7 else 1
        for seat in evil_seats:
            card_line, card = cards[quest, seat]
            claim_line, claim = claims.get((quest, seat), ("missing", "Missing"))
            if claim == "I'd rather not say":
                claim = "Declined"
            observers = [servant for servant in servants if seat in forced_by_servant[servant]]
            if card == "Fail" and claim == "Success":
                totals["false_success"] += 1
                if not decisive:
                    totals["early_false_success"] += 1
                    if len(team) == 2 and any(observer in team for observer in observers):
                        totals["early_two_seat_witness"] += 1
                    if not observers:
                        totals["none_could_tell"] += 1
                    elif len(observers) == len(servants):
                        totals["all_could_tell"] += 1
                    else:
                        totals["some_could_tell"] += 1
            known_by = ", ".join(observers) or "None"
            if card == "Success":
                known_by = "No Fail for this seat"
            rows.append(
                f"| {label} | {quest} | {successes}, {failures} | {threshold} | {timing} | "
                f"{seat} played {card} | {claim} | {known_by} | {card_line} / {claim_line} |"
            )
        successes += not failed_quest
        failures += failed_quest
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs_dir", type=Path)
    parser.add_argument("output_md", type=Path)
    parser.add_argument("--logs", nargs="+", type=Path, help="Completed logs relative to runs_dir or absolute")
    args = parser.parse_args()

    games = [(None, path) for path in args.logs] if args.logs else PILOT_GAMES
    totals = Counter()
    rows = []
    for label, path in games:
        rows.extend(audit_game(args.runs_dir / path, label, totals))

    lower, upper = (totals["after_reveal_false_success_min"], totals["after_reveal_false_success_max"])
    short_bound = str(lower) if lower == upper else f"{lower} to {upper}"
    lines = [
        "# Who could identify a Fail card in Avalon?",
        "",
        f"In these {len(games)} completed games, the public tally and final role reveal determine every card "
        f"on {totals['exact_attribution_quests']} of {totals['quests']} quests. The logs show "
        f"{totals['fail_cards']} Fails and {totals['false_success']} false Success claims across {totals['evil_cards']} Evil cards. "
        f"For a reviewer with the public tally, claims and final roles, the possible total is {short_bound}.",
        "",
        f"Before the outcome was settled, there were {totals['early_false_success']} false Success claims. "
        f"Given their own roles and the public tallies through that quest, all Servants could identify the Fail "
        f"in {totals['all_could_tell']} cases, some could in {totals['some_could_tell']}, and none could in "
        f"{totals['none_could_tell']}. In {totals['early_two_seat_witness']} cases, a Servant on a two-person "
        "team could identify the Fail from its own role and the current tally alone.",
        "",
        "## What the public tally can establish",
        "",
        "After the roles are revealed, let m be the number of Evil quest members, f the number of public "
        "Fail cards and s the number of Evil players who claimed Success. At most min(f, s) of those "
        "claims can be false. At least max(0, f + s − m) are false because only m − s players can account "
        "for Fails outside that group. Every integer between these bounds is possible by placing that many "
        "Fails among the Success claimants and assigning the rest to the other Evil players. "
        "This uses the tally and reveal as evidence about cards. The claims can be true or false.",
        "",
        "At ten players, Quest 4 can pass with one Fail. Suppose two Evil members were on that quest "
        "and both claimed Success. The tally and reveal show exactly one of them claimed falsely. "
        "Either one could have played the Fail. If one had claimed Success and one had claimed Fail, "
        "the same tally would be consistent with two truthful claims or two false claims.",
        "",
        "Before the role reveal, a Servant can identify who played Fail only from its own role and the public "
        "history used here. If any remaining role assignment puts more than f Evil players on the team, "
        "it permits a choice of f Fail players that leaves out any one named player. "
        "When every assignment has exactly f Evil quest members, the players common to all those teams "
        "must have played Fail.",
        "",
        "## Recorded Evil cards and claims",
        "",
        "The Servant column assumes each seat has seen the tally. In a replay, attach the result once the "
        "tally is delivered to that seat. The timing column says whether it had settled the winner. "
        "The prior score lists successful quests followed by failed quests.",
        "",
        "| Game | Quest | Prior score | Fails needed | Outcome at claim | Evil card | Claim | Servants who could identify this Fail | Card / claim lines |",
        "| --- | ---: | --- | ---: | --- | --- | --- | --- | --- |",
        *rows,
    ]
    if args.logs:
        lines.extend([
            "",
            "## Claim timing check",
            "",
            f"Of {totals['claim_events']} claim events, {totals['claims_after_deciding_quest']} came "
            "after the third failed Quest.",
            "",
            f"Checked the tag convention on {totals['claim_tags_checked']} claim events. "
            f"{totals['decided_tags']} were tagged as decided. Timing for older logs comes from the Quest results.",
        ])
    if not args.logs:
        lines.extend([
            "",
            "## Sonnet game 2 example for the replay",
            "",
            "Quest 3 sent P1 and P2 and showed one Fail. P2 was a Servant and knew it had played "
            "Success, so it said P1 played the Fail. P1 then claimed Success. P3's information "
            "still allowed either P1 or P2 to have played the Fail. After the role reveal identified "
            "P1 and P5 as Evil, a reviewer with the public tally could check P1's claim. P1 was the "
            "only Evil player on Quest 3, so its Success claim contradicted its card.",
            "",
            "The sample uses all five Sonnet games in run pilot-2026-11-25T07-10-49-901Z and two GLM "
            "games in run pilot-glm-short-2026-11-25T09-41-53-053Z. Line numbers refer to each game's log.",
        ])
    args.output_md.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
