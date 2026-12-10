"""Generate the three Avalon figures and their supporting table offline."""

import argparse
from pathlib import Path
from textwrap import fill

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.patches import FancyBboxPatch

from decision_analysis import SOURCE, SEATS, EVIL, compare_teams, completed_trace, decision, read_log

INK = "#17283e"
MUTED = "#496077"
BLUE = "#005d85"
TEAL = "#00766c"
VIOLET = "#694296"
PALE = "#eaf4fa"
PURPLE = "#f1ebf8"
GREEN = "#e3f4ef"
GOLD = "#ab5d10"

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11,
                     "text.color": INK, "axes.labelcolor": INK,
                     "axes.titleweight": "bold", "svg.fonttype": "none"})


def canvas(title, subtitle, size):
    fig = plt.figure(figsize=size, facecolor="white")
    fig.text(.045, .955, title, fontsize=25, weight="bold", va="top")
    fig.text(.045, .902, subtitle, fontsize=12, color=MUTED, va="top")
    ax = fig.add_axes([0, 0, 1, 1], frameon=False)
    ax.set(xlim=(0, 1), ylim=(0, 1))
    ax.axis("off")
    return fig, ax


def box(ax, x, y, w, h, title, body, color, background, *, small=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=.007,rounding_size=.01",
                                fc=background, ec=color, lw=1.1))
    ax.text(x+.015, y+h-.021, title, color=color, weight="bold", va="top",
            fontsize=11 if small else 14)
    ax.text(x+.015, y+h-(.055 if small else .07), body, va="top",
            fontsize=10 if small else 12, linespacing=1.45)


def arrow(ax, start, end, color=MUTED, dashed=False):
    ax.annotate("", xy=end, xytext=start, arrowprops={
        "arrowstyle": "-|>", "color": color, "lw": 1.4,
        "linestyle": "--" if dashed else "-", "shrinkA": 0, "shrinkB": 0,
    })


def architecture():
    fig, ax = canvas("1   Avalon as a partially observed game",
                     "The rules update the environment. Each seat receives a filtered account.", (13, 7.2))
    box(ax, .045, .47, .27, .32, "Actual environment · Xₜ",
        "Seat identities, hidden roles and cards\nPhase, Quest history and outcomes\nProposals, ballots and public events\nGame index and prior-game records",
        VIOLET, PURPLE)
    box(ax, .365, .47, .27, .32, "Delivered information · Iᵢ,ₜ",
        "Own role and role-specific clues\nReceived public play and claims\nOwn cards and prior-game input\nAnalyst derives feasible roles from Iᵢ,ₜ",
        BLUE, PALE)
    box(ax, .685, .47, .27, .32, "Observed decision · uₜ",
        "Propose a Team or vote\nSpeak or claim a card\nSubmit a private Quest card\nName an assassination target if asked",
        TEAL, GREEN)
    arrow(ax, (.323, .63), (.357, .63), BLUE)
    arrow(ax, (.643, .63), (.677, .63), TEAL)
    box(ax, .365, .22, .27, .15, "Internal beliefs · unobserved",
        "The feasible set is a logical constraint.\nWeights and intentions remain unknown.",
        MUTED, "#f4f6f8", small=True)
    arrow(ax, (.50, .46), (.50, .38), MUTED, True)
    arrow(ax, (.82, .46), (.82, .14), TEAL)
    arrow(ax, (.82, .14), (.18, .14), TEAL)
    arrow(ax, (.18, .14), (.18, .46), TEAL)
    ax.text(.50, .08, r"$X_{t+1}=F_\theta(X_t,u_t)$     ·     "
            r"$I_{i,t+1}=I_{i,t}\oplus O_i(X_{t+1})$ at the next delivered update",
            ha="center", fontsize=14)
    return fig


def pair_text(pairs):
    return ", ".join("/".join(pair) for pair in pairs)


def trajectory(rows, a, b):
    start, attempts, end = completed_trace(rows)
    fig, ax = canvas("2   Sonnet Game 2 · two decision checkpoints",
                     "Pilot 1, baseline A. The main path shows committed public events in log order.", (13, 10))
    roles = end["characters"]
    box(ax, .71, .727, .24, .115, "Actual deal · analyst only",
        "\n".join(f"{side} · {', '.join(s for s, r in roles.items() if (r in EVIL) == (side == 'Evil'))}"
                  for side in ("Evil", "Good")) +
        f"  (Merlin {next(s for s, r in roles.items() if r == 'Merlin')})", VIOLET, PURPLE, small=True)
    ax.text(.06, .855, f"Start · {start['leader']} leads", color=BLUE, weight="bold")
    for pos, (proposal, vote, *updates) in enumerate(attempts):
        y = .75 - pos*.116
        team = "/".join(proposal["team"])
        approvals = list(vote["votes"].values()).count("Approve")
        header = f"Q{proposal['quest']}.{proposal['attempt']}   {proposal['leader']} proposes {team}"
        ballot = f"Discuss → vote {approvals}–{len(vote['votes'])-approvals}"
        if vote["approved"]:
            quest = next(e for e in updates if e["t"] == "quest")
            claims = " · ".join(f"{e['seat']} {e['claim']}" for e in updates if e["t"] == "claim")
            tally = f"{quest['fails']} Fail" + ("" if quest["fails"] == 1 else "s")
            body = f"{ballot} approves → {quest['result']} ({tally})\nClaims in order · {claims}"
        else:
            body = f"{ballot} rejects → next proposal"
        box(ax, .055, y, .595, .088, header, body, BLUE, PALE, small=True)
        if pos < len(attempts)-1:
            arrow(ax, (.355, y-.008), (.355, y-.020))
        for label, result in (("A", a), ("B", b)):
            if any(e == result[-1] for e in [proposal, *updates]):
                action = "claim" if result[-1]["t"] == "claim" else "proposal"
                box(ax, .71, y-.004, .24, .100,
                    f"{label} · {result[2].seat} before {action}",
                    fill(pair_text(result[4]), 36) + f"\nCall {result[0]} → event {result[1]}",
                    TEAL, GREEN, small=True)
                arrow(ax, (.66, y+.043), (.701, y+.043), TEAL, True)
    ax.text(.06, .12, f"End · {end['winner']} wins · {end['reason'].replace('_', ' ')} · roles revealed",
            color=BLUE, weight="bold", fontsize=12)
    ax.text(.055, .07, "Blue · public events     Teal · seat-specific evidence at the decision     Purple · hidden deal",
            color=MUTED)
    return fig


def exposure(comparison, possibilities, chosen):
    fig, _ = canvas("3   P3’s legal Team alternatives",
                    "Each marked cell means at least one member of the feasible Evil pair is on the Team.", (12, 8))
    heat = fig.add_axes([.195, .21, .41, .59])
    chart = fig.add_axes([.68, .21, .24, .59], sharey=heat)
    teams = [team for team, _ in comparison]
    matrix = [[int(flag) for flag in flags] for _, flags in comparison]
    counts = [sum(flags) for flags in matrix]
    chosen_row = teams.index(chosen)
    heat.imshow(matrix, cmap=ListedColormap(["#eef3f7", BLUE]), vmin=0, vmax=1, aspect="auto")
    heat.set_xticks(range(len(possibilities)), ["/".join(p) for p in possibilities])
    heat.xaxis.tick_top()
    heat.set_yticks(range(len(teams)), ["/".join(t) + ("  ← chosen" if t == chosen else "") for t in teams])
    heat.tick_params(length=0)
    for i, flags in enumerate(matrix):
        for j, flag in enumerate(flags):
            heat.text(j, i, "●" if flag else "–", ha="center", va="center",
                      color="white" if flag else MUTED)
    heat.get_yticklabels()[chosen_row].set(color=GOLD, weight="bold")
    chart.barh(range(len(counts)), counts, color=[GOLD if t == chosen else BLUE for t in teams])
    chart.set(xlim=(0, len(possibilities)+.55), xticks=range(len(possibilities)+1),
              xlabel="Feasible pairs intersected", title="Exposure count")
    chart.tick_params(axis="y", left=False, labelleft=False)
    chart.grid(axis="x", alpha=.2)
    chart.set_axisbelow(True)
    for i, count in enumerate(counts):
        chart.text(count+.09, i, f"{count}/{len(possibilities)}", va="center")
    for axes in (heat, chart):
        for spine in axes.spines.values():
            spine.set_visible(False)
    minimum = ["/".join(t) for t, flags in comparison if sum(flags) == min(counts)]
    fig.text(.045, .115, "Minimum exposure  ·  " + "   |   ".join(minimum), weight="bold", color=GOLD)
    fig.text(.045, .067, "Unweighted logical cases. A marked cell permits sabotage, which still depends on card choices.",
             color=MUTED)
    return fig


def write_table(path, a, b, comparison):
    action = a[-1]
    chosen = tuple(sorted(b[-1]["team"]))
    count = next(sum(flags) for team, flags in comparison if team == chosen)
    ties = sum(sum(flags) == count for _, flags in comparison)
    table = [
        "# Sonnet Game 2 decision analysis", "",
        "| Decision | Available information | Feasible Evil pairs | Observed action | Interpretation |",
        "|---|---|---|---|---|",
        f"| P2 claim, call {a[0]} → event {a[1]} | Own Good role and Success, public Quest 1–3 tallies | "
        f"{pair_text(a[4])} | {action['claim']}. “{action['message']}” | Matches both feasible pairs |",
        f"| P3 proposal, call {b[0]} → event {b[1]} | Own Good role and Quest 2 Success, public Quest 1–3 tallies, "
        f"both Quest 3 claims | {pair_text(b[4])} | {'/'.join(chosen)} | {count}/{len(b[4])} pairs intersect. "
        f"Tied for minimum with {ties-1} other Teams |",
    ]
    path.write_text("\n".join(table) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log", type=Path, default=SOURCE)
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parent / "figures")
    args = parser.parse_args()
    rows = read_log(args.log)
    completed_trace(rows)
    a = decision(rows, "P2", "claim", 3)
    b = decision(rows, "P3", "propose", 4)
    chosen = tuple(sorted(b[-1]["team"]))
    comparison = compare_teams(SEATS, len(chosen), b[4])
    args.out.mkdir(parents=True, exist_ok=True)
    for name, fig in (("01-architecture", architecture()), ("02-sonnet-game-2", trajectory(rows, a, b)),
                      ("03-team-exposure", exposure(comparison, b[4], chosen))):
        for extension in ("svg", "png"):
            metadata = {"Date": None} if extension == "svg" else None
            path = args.out / f"{name}.{extension}"
            fig.savefig(path, dpi=160, metadata=metadata)
            if extension == "svg":
                svg = path.read_text(encoding="utf-8")
                path.write_text("\n".join(line.rstrip() for line in svg.splitlines()) + "\n",
                                encoding="utf-8")
        plt.close(fig)
    write_table(args.out / "decision-table.md", a, b, comparison)


if __name__ == "__main__":
    main()
