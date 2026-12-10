"""Render the README figures from the shareable result snapshots, with no API calls."""

import json
from collections import Counter, defaultdict
from pathlib import Path

from matplotlib.figure import Figure
from matplotlib.patches import FancyArrowPatch

RESULTS = Path(__file__).resolve().parent / "results"
BLUE = "#254f73"
RED = "#a02d40"
ORANGE = "#985000"


def read(path):
    return json.loads((RESULTS / path).read_bytes())


def save(fig, name):
    for extension in ("png", "svg"):
        path = RESULTS / f"{name}.{extension}"
        fig.savefig(path, dpi=150, bbox_inches="tight", pad_inches=.24)
        if extension == "svg":
            content = path.read_text(encoding="utf-8")
            path.write_text("\n".join(line.rstrip() for line in content.splitlines()) + "\n",
                            encoding="utf-8")


def scores(mini, opus):
    fig = Figure(figsize=(9, 3.3))
    ax = fig.subplots()
    for index, (name, report) in enumerate((("Claude Opus 5.5", opus), ("GPT-4.1 Mini", mini))):
        for metric, offset, color in (("precision", -.16, BLUE), ("recall", .16, "#117c73")):
            score = report["structural"][metric]
            ax.barh(index + offset, score, height=.27, color=color,
                    label=metric.capitalize() if index == 0 else None)
            ax.text(score+.018, index+offset, f"{score:.0%}", va="center", fontsize=10)
    ax.set(yticks=[0, 1], yticklabels=["Claude Opus 5.5", "GPT-4.1 Mini"], xlim=(0, 1.06))
    ax.invert_yaxis()
    ax.set_xticks([0, .2, .4, .6, .8, 1], ["0%", "20%", "40%", "60%", "80%", "100%"])
    ax.set_title("Exact transition-label agreement", loc="left", fontsize=15, weight="bold", pad=28)
    ax.legend(loc="upper right", bbox_to_anchor=(1, 1.24), frameon=False, ncols=2)
    ax.grid(axis="x", alpha=.2)
    ax.set_axisbelow(True)
    for spine in ax.spines.values():
        spine.set_visible(False)
    fig.subplots_adjust(left=.22, right=.97, bottom=.27, top=.79)
    fig.text(.22, .045, "DeepSeek V4.1 Flash · Two attempts · No JSON submitted; no score",
             fontsize=11, color="#424c56")
    save(fig, "01-model-comparison")


def draw_graph(ax, model, title, highlighted=(), mark=RED, wrong_score=False):
    states = {s["id"]: s for s in model["states"]}
    ax.set_title(title, loc="left", fontsize=13, weight="bold")
    ax.set(xlim=(-.5, 3.55), ylim=(-1.22, 1.22))
    ax.axis("off")
    layers = defaultdict(list)
    for sid, state in states.items():
        layers[state["depth"]].append(sid)
    if max(map(len, layers.values())) > 2:
        ax.set_ylim(-1.72, 1.72)
    pos = {sid: (depth, (len(layer)-1-2*i)*.68)
           for depth, layer in layers.items() for i, sid in enumerate(layer)}
    counts = Counter((e["source"], e["target"]) for e in model["transitions"])
    seen = Counter()
    for edge in model["transitions"]:
        source, target = edge["source"], edge["target"]
        a, b = states[source], states[target]
        sig = (a["depth"], a["phase"], edge["action"], edge["outcome"], b["depth"], b["phase"])
        color = mark if sig in highlighted else BLUE
        x, y = pos[source]
        xx, yy = pos[target]
        pair = source, target
        offset = seen[pair] - (counts[pair]-1)/2
        seen[pair] += 1
        backward = xx < x
        bend = -.2 if backward else .38*offset
        start = (x + (.22 if xx > x else -.22), y)
        end = (xx - (.22 if xx > x else -.22), yy)
        ax.add_patch(FancyArrowPatch(start, end, arrowstyle="-|>", mutation_scale=12,
                                    connectionstyle=f"arc3,rad={bend}", color=color, lw=1.4,
                                    linestyle="--" if backward else "-"))
        edge_y = (y+yy)/2 - bend*(xx-x)/3 - offset*.19
        if backward:
            edge_y -= .28
        ax.text((x+xx)/2, edge_y, f"{edge['action']}\n{edge['outcome'].replace('_', ' ')}",
                ha="center", va="center", fontsize=8.5, color=color, parse_math=False,
                bbox={"fc":"white", "ec":"none", "pad":1}, zorder=3)
    for i, (sid, state) in enumerate(states.items()):
        x, y = pos[sid]
        color = RED if wrong_score and state["successes"] == 0 else BLUE
        tag = (" · start" if sid == model["initial"] else
               " · terminal" if state["terminal"] else "")
        card_tally = {"pass_zero": "\n0 Fails this Quest", "pass_one": "\n1 Fail this Quest"}.get(sid, "")
        winner = "\nEvil win fixed" if state["winner"] == "Evil" else ""
        ax.text(x, y, f"{state['phase'].capitalize()}{tag}\n"
                f"Q{state['quest']} · {state['leader']} · d{state['depth']}\n"
                f"{state['successes']}S : {state['failures']}F · {state['rejections']} rejects"
                f"{card_tally}{winner}", ha="center", va="center", color=color, fontsize=9,
                bbox={"boxstyle":"round,pad=.42", "fc":"#f6f8fb", "ec":color,
                      "lw":2 if state["terminal"] else 1}, zorder=4)


def comparison(slug, basename, name, note, wrong_score=False):
    model = read(f"{slug}/model.json")
    reference = read(f"{slug}/reference.json")["graph"]
    scoring = read(f"{slug}/validation.json")["structural"]
    fig = Figure(figsize=(10, 6.2), layout="constrained")
    model_ax, ref_ax = fig.subplots(2, 1)
    draw_graph(model_ax, model, f"{name} submission · red edges are unsupported",
               {tuple(e) for e in scoring["unsupported"]}, wrong_score=wrong_score)
    draw_graph(ref_ax, reference, "Rules reference · orange edges are missing from the submission",
               {tuple(e) for e in scoring["missing"]}, mark=ORANGE)
    fig.supxlabel(note, fontsize=9.5)
    save(fig, basename)


def main():
    mini = read("gpt-4.1-mini/validation.json")
    opus = read("claude-opus-5.5/validation.json")
    scores(mini, opus)
    comparison("claude-opus-5.5", "02-opus-vs-reference", "Opus",
               "Only exact-label mismatch: propose(Team) versus propose. The score remains 80%.")
    comparison("gpt-4.1-mini", "03-mini-vs-reference", "Mini",
               "Red node outlines mark an incorrect 0–2 score. The checkpoint score was 1–2.", True)
    fig = Figure(figsize=(10, 4.2), layout="constrained")
    draw_graph(fig.subplots(), read("ten-player-percival/reference.json"),
               "Ten-player reference · before Percival’s first Quest 4 vote")
    fig.supxlabel("Six approvals advance the Team. Zero or one Fail succeeds; two or more fail.", fontsize=10)
    save(fig, "04-ten-player-percival")


if __name__ == "__main__":
    main()
