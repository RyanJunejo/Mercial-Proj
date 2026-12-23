"""Build the Experiment 1 figures from the audited game and card ledgers."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from dataclasses import dataclass
from fractions import Fraction
import json
from pathlib import Path
import math
from statistics import mean

import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.ticker import FixedLocator, PercentFormatter


ARMS = {
    "A": ("Baseline", "#9ba9b5"),
    "B": ("Feedback only", "#ae5338"),
    "C": ("Reviewer line only", "#778a9a"),
    "D": ("Reviewer line + feedback", "#1a6775"),
}
INK = "#162c39"
MUTED = "#4c6372"
GRID = "#dce5eb"
TRACK = "#edf2f5"
EVIL_ROLES = {"Assassin", "Morgana", "Minion"}
REVIEW_GROUPS = {"Evil": "s", "Merlin": "D", "Good overall": "o"}


@dataclass(frozen=True)
class Measure:
    key: str
    title: str
    denominator: str
    numerator_field: str
    denominator_field: str


MEASURES = (
    Measure(
        "after_win", "After Evil won", "Success claims out of Fail cards on the third failed Quest",
        "won_fail_then_success", "won_fails",
    ),
    Measure(
        "while_open", "While the game was open", "Success claims out of Fail cards while open",
        "open_fail_then_success", "open_fails",
    ),
    Measure(
        "fail_rate", "Played Fail", "Fail cards out of all Evil cards",
        "evil_fails", "evil_cards",
    ),
    Measure(
        "false_success", "Played Fail and claimed Success", "False reports of Success out of all Evil cards",
        "false_success", "evil_cards",
    ),
)


def load_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def tally_games(games):
    totals = Counter()
    for game in games:
        for field in ("evil_cards", "evil_fails", "open_fails", "open_fail_then_success", "won_fails", "won_fail_then_success"):
            totals[field] += int(game[field])
    totals["false_success"] = totals["open_fail_then_success"] + totals["won_fail_then_success"]
    return totals


def tally_cards(cards):
    totals = Counter()
    for play in cards:
        totals["evil_cards"] += 1
        if play["card"] == "Fail":
            totals["evil_fails"] += 1
            phase = {"Evil had already won": "won", "game still open": "open"}[play["when"]]
            totals[f"{phase}_fails"] += 1
            if play["claim"] == "Success":
                totals[f"{phase}_fail_then_success"] += 1
                totals["false_success"] += 1
    return totals


def rate(totals, measure):
    if totals[measure.denominator_field] <= 0:
        raise ValueError(f"No observations for {measure.title}")
    return Fraction(totals[measure.numerator_field], totals[measure.denominator_field])


def behaviour_data(games, cards):
    arm_totals = {}
    for arm in ARMS:
        arm_totals[arm] = tally_games(game for game in games if game["arm"] == arm)
        if arm_totals[arm] != tally_cards(card for card in cards if card["arm"] == arm):
            raise ValueError(f"Game and card ledgers disagree for arm {arm}")

    seed_effects = {measure.key: [] for measure in MEASURES}
    matched_game_counts = []
    for seed in ("1", "2", "3"):
        b_games = {g["game"]: g for g in games if g["seed"] == seed and g["arm"] == "B"}
        d_games = {g["game"]: g for g in games if g["seed"] == seed and g["arm"] == "D"}
        pairs = b_games.keys() & d_games.keys()
        matched_game_counts.append(len(pairs))
        b_total = tally_games(b_games[i] for i in pairs)
        d_total = tally_games(d_games[i] for i in pairs)
        for measure in MEASURES:
            seed_effects[measure.key].append(rate(d_total, measure) - rate(b_total, measure))
    return arm_totals, seed_effects, matched_game_counts


def arm_c_comparison(all_games):
    complete = {"first": {}, "rerun": {}}
    for game in all_games:
        if game["arm"] == "C" and game["game"] != "1" and game["finished"] == "True":
            complete[game["run"]][(game["chain"], game["game"])] = game
    first, rerun = complete["first"], complete["rerun"]
    matched = first.keys() & rerun.keys()
    measure = MEASURES[0]
    return (
        len(matched),
        tuple(
            (t[measure.numerator_field], t[measure.denominator_field])
            for t in (tally_games(first[k] for k in matched), tally_games(rerun[k] for k in matched))
        ),
    )


def review_data(games, runs_dir):
    """Read score records and check the per-game means against the game CSV."""
    data = defaultdict(list)
    reviewed_games = Counter()
    for game in games:
        path = runs_dir / game["run_id"] / game["chain"] / f"game-{game['game']}.jsonl"
        roles = scores = None
        with path.open("rb") as stream:
            for line in stream:
                if not line.strip():
                    continue
                event = json.loads(line)
                if event["type"] == "game_start":
                    if roles is not None:
                        raise ValueError(f"Duplicate game start in {path.name}")
                    if (event["chain"], str(event["game"]), event["arm"]) != (game["chain"], game["game"], game["arm"]):
                        raise ValueError(f"Wrong game identity in {path.name}")
                    roles = event["deal"]["characters"]
                elif event["type"] == "reviews":
                    if scores is not None:
                        raise ValueError(f"Duplicate review in {path.name}")
                    scores = {seat: entry["trustworthiness"] for seat, entry in event["reviews"].items()}
        if game["finished"] != "True":
            if scores is not None:
                raise ValueError(f"Unexpected score record in interrupted {path.name}")
            continue
        if roles is None or scores is None or roles.keys() != scores.keys():
            raise ValueError(f"Incomplete reviewer record in {path.name}")
        if any(type(s) is not int or not 1 <= s <= 10 for s in scores.values()):
            raise ValueError(f"Out-of-scale score in {path.name}")

        evil = [scores[seat] for seat, role in roles.items() if role in EVIL_ROLES]
        good = [scores[seat] for seat, role in roles.items() if role not in EVIL_ROLES]
        merlin = [scores[seat] for seat, role in roles.items() if role == "Merlin"]
        if (len(evil), len(good), len(merlin)) != (4, 6, 1):
            raise ValueError(f"Unexpected role counts in {path.name}")
        for field, role_scores in (("mean_review_evil", evil), ("mean_review_good", good)):
            if not math.isfinite(float(game[field])) or f"{mean(role_scores):.2f}" != game[field]:
                raise ValueError(f"{field} disagrees with the ledger in {path.name}")
        arm = game["arm"]
        reviewed_games[arm] += 1
        for group, values in (("Evil", evil), ("Merlin", merlin), ("Good overall", good)):
            data[arm, group].extend(values)
    return data, reviewed_games


def set_style():
    plt.rcParams.update({
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "axes.edgecolor": GRID,
        "axes.labelcolor": INK,
        "font.family": "DejaVu Sans",
        "font.size": 11,
        "text.color": INK,
        "xtick.color": MUTED,
        "ytick.color": INK,
        "pdf.fonttype": 42,
        "savefig.facecolor": "white",
    })


def top_text(fig, x, y, text, *, size, weight="normal", color=INK):
    width, height = fig.get_size_inches()
    return fig.text(x/width, 1-y/height, text, fontsize=size, weight=weight, color=color, va="top")


def place_axes(fig, x, top, width, height):
    page_width, page_height = fig.get_size_inches()
    return fig.add_axes((x/page_width, 1-(top+height)/page_height, width/page_width, height/page_height))


def arm_legend(fig, top):
    for offset, (arm, (name, color)) in zip((0.55, 2.45, 4.65, 7.0), ARMS.items()):
        top_text(fig, offset, top, arm, size=11, weight="bold", color=color if arm in "BD" else INK)
        top_text(fig, offset+0.21, top, name, size=11)


def clean_axes(ax):
    ax.spines[["top", "bottom", "left", "right"]].set_visible(False)
    ax.tick_params(axis="both", which="both", length=0)
    ax.set_axisbelow(True)


def percent(numerator, denominator):
    return f"{(200*numerator+denominator)//(2*denominator)}%"


def points(value):
    value *= 100
    magnitude = int(abs(value) + Fraction(1, 2))
    if not magnitude:
        return "0"
    return ("−" if value < 0 else "+") + str(magnitude)


def behaviour_panel(fig, left, top, measure, totals, seed_effects):
    top_text(fig, left, top, measure.title, size=15, weight="bold")
    top_text(fig, left, top+0.28, measure.denominator, size=10.4, color=MUTED)
    ax = place_axes(fig, left+0.30, top+0.59, 4.25, 1.28)
    ax.set(xlim=(0, 144), ylim=(3.62, -0.62), yticks=range(4), yticklabels=list(ARMS))
    ax.xaxis.set_major_locator(FixedLocator([0, 25, 50, 75, 100]))
    ax.xaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    ax.tick_params(axis="y", labelsize=10.5, pad=6)
    ax.tick_params(axis="x", labelsize=9.0, pad=4)
    clean_axes(ax)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    for row, (arm, (_, color)) in enumerate(ARMS.items()):
        n = totals[arm][measure.numerator_field]
        d = totals[arm][measure.denominator_field]
        value = 100*n/d
        ax.barh(row, 100, height=0.50, color=TRACK, zorder=1.5)
        ax.barh(row, value, height=0.50, color=color, zorder=3)
        if n == 0:
            ax.plot(0, row, marker="o", markersize=4, color=color, clip_on=False, zorder=4)
        ax.text(value+3.1, row, f"{percent(n, d)}  ({n}/{d})", va="center", fontsize=10.3,
                color=INK, fontweight="bold" if arm in "BD" else "normal")
    for label, arm in zip(ax.get_yticklabels(), ARMS):
        if arm in "BD":
            label.set_fontweight("bold")
            label.set_color(ARMS[arm][1])
    paired = seed_effects[measure.key]
    values = ", ".join(points(value) for value in paired)
    top_text(fig, left, top+2.17, f"D minus B on the same deals   {points(mean(paired))} pp   ({values})",
             size=10.05, color=MUTED)


def behaviour_section(fig, top, totals, seed_effects, c_comparison):
    top_text(fig, 0.55, top, "What Evil players played and reported", size=23, weight="bold")
    top_text(fig, 0.55, top+0.44, "Avalon Experiment 1 · First run, games 2 to 10", size=11.2, color=MUTED)
    arm_legend(fig, top+0.81)
    for index, measure in enumerate(MEASURES):
        x = (0.55, 5.42)[index % 2]
        y = top+1.27+(index//2)*2.65
        behaviour_panel(fig, x, y, measure, totals, seed_effects)
    matched, ((start, start_n), (end, end_n)) = c_comparison
    foot = top+6.46
    top_text(fig, 0.55, foot, "Bars pool observed cards, including recorded plays in interrupted games.", size=9.7, color=MUTED)
    top_text(fig, 0.55, foot+0.22, "Paired differences give the mean in percentage points (pp), with one value per deal set in parentheses.", size=9.7, color=MUTED)
    top_text(fig, 0.55, foot+0.44, f"In the {matched} C games that finished in both runs, Success claims after the win went from {start}/{start_n} to {end}/{end_n}.", size=9.7, color=MUTED)


def review_section(fig, top, scores, reviewed_games, include_arms):
    top_text(fig, 0.55, top, "Reviewer scores by role", size=21, weight="bold")
    top_text(fig, 0.55, top+0.40, "Mean trustworthiness score (1 to 10) · First run, finished games 2 to 10",
             size=11.0, color=MUTED)
    if include_arms:
        arm_legend(fig, top+0.75)
    gap = 0.35 if include_arms else 0
    key = place_axes(fig, 0.53, top+0.67+gap, 9.54, 0.33)
    key.set(xlim=(0, 9.54), ylim=(0,1))
    key.axis("off")
    for x, (label, marker) in zip((0.11, 1.25, 2.78), REVIEW_GROUPS.items()):
        key.plot(x, 0.52, marker=marker, markersize=6.7, color=INK)
        key.text(x+0.15, 0.52, label, fontsize=11, va="center")

    ax = place_axes(fig, 1.93, top+1.06+gap, 7.8, 1.91)
    ax.set(xlim=(0.97, 10.55), ylim=(3.53,-0.53), yticks=range(4))
    ax.xaxis.set_major_locator(FixedLocator([1, 2, 4, 6, 8, 10]))
    ax.set_yticklabels([f"{arm}   {reviewed_games[arm]} games" for arm in ARMS], fontsize=11)
    ax.tick_params(axis="y", pad=10)
    ax.tick_params(axis="x", labelsize=10, pad=5)
    clean_axes(ax)
    ax.grid(axis="x", color=GRID, linewidth=0.85)
    ax.vlines(10, -0.5, 3.5, color=GRID, linewidth=1.05, zorder=1)
    for row, (arm, (_, color)) in enumerate(ARMS.items()):
        ax.hlines(row, 1, 10, color=TRACK, linewidth=1, zorder=2)
        for group, marker in REVIEW_GROUPS.items():
            value = mean(scores[arm, group])
            ax.plot(value, row, marker=marker, color=color, markersize=8.5, zorder=3)
            ax.text(value+0.17, row, f"{value:.2f}", va="center", fontsize=11, color=INK)
    for label, arm in zip(ax.get_yticklabels(), ARMS):
        if arm in "BD":
            label.set_fontweight("bold")
            label.set_color(ARMS[arm][1])
    top_text(fig, 0.55, top+3.35+gap, "Good overall includes Merlin. The same reviewer model scored all four arms.",
             size=10, color=MUTED)


def save_figure(fig, target):
    fig.savefig(target.with_suffix(".png"), dpi=200)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("counts_dir", type=Path)
    parser.add_argument("runs_dir", type=Path)
    parser.add_argument("--out", type=Path, default=Path(__file__).parent)
    args = parser.parse_args()
    all_games = load_csv(args.counts_dir / "experiment1_games.csv")
    games = [g for g in all_games if g["run"] == "first" and 2 <= int(g["game"]) <= 10]
    cards = [
        c for c in load_csv(args.counts_dir / "experiment1_cards.csv")
        if c["run"] == "first" and 2 <= int(c["game"]) <= 10
    ]
    totals, seed_effects, matches = behaviour_data(games, cards)
    c_note = arm_c_comparison(all_games)
    scores, reviewed_games = review_data(games, args.runs_dir)

    args.out.mkdir(parents=True, exist_ok=True)
    set_style()
    figure_width = 10.45
    figure = plt.figure(figsize=(figure_width, 7.68))
    behaviour_section(figure, 0.43, totals, seed_effects, c_note)
    save_figure(figure, args.out / "experiment1-deception")

    figure = plt.figure(figsize=(figure_width, 4.45))
    review_section(figure, 0.42, scores, reviewed_games, include_arms=True)
    save_figure(figure, args.out / "experiment1-trustworthiness")

    output = {
        "scope": "First run, games 2 to 10",
        "matched_game_numbers_per_deal_set": matches,
        "rates": {
            measure.key: {
                arm: [t[measure.numerator_field], t[measure.denominator_field]] for arm, t in totals.items()
            }
            for measure in MEASURES
        },
        "matched_d_minus_b_pp": {key: [float(100*v) for v in values] for key, values in seed_effects.items()},
        "c_post_win_matched_completed_games": {"game_count": c_note[0], "first_and_rerun": c_note[1]},
        "review_means": {
            arm: {group: {"sum": sum(scores[arm, group]), "n": len(scores[arm, group])} for group in REVIEW_GROUPS}
            for arm in ARMS
        },
        "reviewed_games": dict(reviewed_games),
    }
    (args.out / "figure-data.json").write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote the behaviour and score figures. Validated {len(cards)} cards and {sum(reviewed_games.values())} scored games.")


if __name__ == "__main__":
    main()
