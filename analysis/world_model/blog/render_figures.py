from fractions import Fraction as F
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = Path(__file__).resolve().parent
BLUE, GOLD, RED = "#245E85", "#9A4D0E", "#A3333A"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "svg.fonttype": "none", "savefig.facecolor": "white"})


def save(fig, name):
    for suffix in ("svg", "png"):
        fig.savefig(OUT / f"{name}.{suffix}", dpi=300, bbox_inches="tight", pad_inches=.24)
    plt.close(fig)


def structure_figure(data):
    s = data["structure"]
    fig, (left, right) = plt.subplots(1, 2, figsize=(10, 3.5),
                                     gridspec_kw={"width_ratios": [1, 1.55]})
    fig.suptitle("All edges matched, yet the Fail guard allowed impossible outcomes",
                 x=.02, ha="left", fontweight="bold", fontsize=14)
    left.set_title("A   Matches in the ten-player graph", loc="left", fontweight="bold")
    rows = [("Projected signatures", s["projected_matched"], s["projected_unique"][1]),
            ("State-aware edges", s["state_aware_matched"], s["physical_edges"][1])]
    for i, (label, hits, total) in enumerate(rows):
        y = 1 - i
        left.barh(y, hits / total, height=.42, color=BLUE)
        left.text(.05, y, f"{label}   {hits}/{total}", va="center", color="white", fontweight="bold")
    left.set(xlim=(0, 1.02), ylim=(-.66, 1.67), yticks=[], xticks=[])
    left.spines[["left", "bottom"]].set_visible(False)
    right.set_title("B   Quest 4 counts at P8's checkpoint", loc="left", fontweight="bold")
    legal = data["feasible_counts"]
    allowed = data["archived_guard_pilot"]["claimed_fail_counts"]
    extra = data["archived_guard_pilot"]["extra_counts"]
    right.scatter(legal[:2], [1]*2, s=130, facecolors="white", edgecolors=BLUE, linewidths=2)
    right.scatter(legal[2:], [1]*2, s=130, color=BLUE)
    right.scatter(allowed, [0]*len(allowed), s=100, color=BLUE)
    right.scatter(extra, [0]*len(extra), s=160, marker="X", color=RED, zorder=4)
    right.text(4.5, .32, "Impossible", color=RED, ha="center", fontweight="bold")
    right.set(xlim=(-.4, 5.4), ylim=(-.5, 1.6), xticks=range(6), yticks=[1, 0],
              yticklabels=["Legal tally", "Opus Fail guard"], xlabel="Number of Fail cards")
    right.spines["left"].set_visible(False)
    right.tick_params(axis="y", length=0)
    fig.subplots_adjust(top=.75, bottom=.22, wspace=.55)
    fig.text(.02, .02, f"One Opus submission  |  {data['evil_sets']} compatible Evil sets  |  "
             "Open circles denote legal Quest Success tallies.", fontsize=9)
    save(fig, "01-structure-and-semantics")


def decisions_figure(data):
    pivot = data["threshold"]["pivotal"]
    q5 = data["quest5"]["primary"]
    labels = ["Q4 synthetic threshold", *q5]
    ref = [F(pivot["reference_values"]["Approve"]) - F(pivot["reference_values"]["Reject"])]
    alt = [F(pivot["candidate_values"]["Approve"]) - F(pivot["candidate_values"]["Reject"])]
    regret = [F(pivot["reference_regret"])]
    for row in q5.values():
        ref.append(F(row["exact"]["margin"]))
        alt.append(F(row["candidate"]["margin"]))
        regret.append(F(row["reference_regret"]))
    fig, (left, right) = plt.subplots(1, 2, figsize=(10.5, 4.3),
                                     gridspec_kw={"width_ratios": [2.5, 1]})
    fig.suptitle("A synthetic threshold error flipped the vote; tally loss did not",
                 x=.02, ha="left", fontweight="bold", fontsize=14)
    left.set_title("A   Approve value minus Reject value", loc="left", fontweight="bold")
    right.set_title("B   Reference regret", loc="left", fontweight="bold")
    for y, (a, b) in enumerate(zip(ref, alt)):
        left.plot([a, b], [y, y], color="#9BA5AD", lw=2, zorder=0)
    y = list(range(len(labels)))
    left.scatter(ref, y, s=85, facecolors="white", edgecolors=BLUE, linewidths=1.8, label="Reference")
    left.scatter(alt, y, s=33, marker="D", color=GOLD, label="Modified")
    left.axvline(0, color="#4D5358", lw=1, ls="--")
    left.set(yticks=y, yticklabels=labels, ylim=(5.55, -.65), xlim=(-.19, .17),
             xlabel="Local expected utility margin")
    left.legend(loc="lower center", bbox_to_anchor=(.5, -.42), ncol=2, frameon=False)
    right.barh(y, regret, color=RED, height=.42)
    right.scatter([0]*5, y[1:], s=20, color="#4D5358", clip_on=False, zorder=3)
    right.text(.08, 0, f"{float(regret[0]):.3f}", ha="center", va="center", color="white", fontweight="bold")
    right.set(yticks=[], ylim=(5.55, -.65), xlim=(0, .145), xticks=[0, .05, .10],
              xlabel="Local utility lost")
    for ax in (left, right):
        ax.axhline(.5, lw=.7, color="#ADB5BA")
    fig.subplots_adjust(left=.22, top=.77, bottom=.27, wspace=.28)
    fig.text(.02, .005, "Q4 changes the Fail threshold. Q5-01â€“05 remove a prior public Fail count. "
             "Each row pairs the same planner with two inputs.", fontsize=9)
    save(fig, "02-decision-consequences")


def render(data):
    fig, ax = plt.subplots(figsize=(8.6, 4.1))
    cells = data["grid"]
    probs = list(dict.fromkeys(c["fail_probability"] for c in cells))
    retries = list(dict.fromkeys(c["retry"] for c in cells))
    for c in cells:
        x, y = retries.index(c["retry"]), probs.index(c["fail_probability"])
        flip = c["reference_vote"] != c["mutant_vote"]
        ax.add_patch(plt.Rectangle((x-.47, y-.45), .94, .9,
                                  color="#205C7B" if flip else "#E8EFF2"))
        ax.text(x, y, f"Flip\n{float(F(c['reference_regret'])):.3f}" if flip else "Same vote\n0",
                ha="center", va="center", color="white" if flip else "#173743", fontsize=11)
    ax.set(xlim=(-.5, 3.5), ylim=(2.55, -.55), xticks=range(4), xticklabels=retries,
           yticks=range(3), yticklabels=probs, xlabel="Retry utility",
           ylabel="Independent Fail probability\nper Evil Team member")
    ax.tick_params(length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.set_title("The Quest 4 threshold flip depends on the card policy",
                 loc="left", fontweight="bold", pad=14)
    fig.text(.025, .015, "Pivotal ballot. Cells show vote change and reference regret.\n"
             "The archived deterministic policy is outside this grid and produced 0.126 regret.", fontsize=9)
    fig.subplots_adjust(left=.20, right=.98, bottom=.24, top=.85)
    for ext in ("svg", "png"):
        fig.savefig(OUT / f"quest4-policy-sensitivity.{ext}", dpi=300, bbox_inches="tight", pad_inches=.18)
    plt.close(fig)



from reproduce import collect

if __name__ == "__main__":
    evidence = collect()
    structure_figure(evidence)
    decisions_figure(evidence)
    render(evidence)
