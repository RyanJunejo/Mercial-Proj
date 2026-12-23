"""Compare C and A using the 23 deals completed in both C runs."""
import sys
import csv
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

ledger, destination = map(Path, sys.argv[1:])
with ledger.open(encoding="utf-8-sig", newline="") as src:
    records = list(csv.DictReader(src))
    games = {(g["run"], g["chain"], int(g["game"])): g for g in records}
    if len(games) != len(records):
        raise ValueError("Duplicate game key")

# Games 2 to 10 in arm C that finished in both runs.
deals = [(s, n) for s in "123" for n in range(2, 11)
         if all(games.get((r, "c" + s, n), {}).get("finished") == "True" for r in ("first", "rerun"))]
if len(deals) != 23:
    raise ValueError("Expected 23 completed deal pairs in C")

def counts(pick):
    rows = [games[pick(s, n)] for s, n in deals]
    if not all(r["finished"] == "True" for r in rows):
        raise ValueError("An interrupted game entered the matched comparison")
    t = lambda c: sum(int(r[c]) for r in rows)
    return [(t("evil_fails"), t("evil_cards")), (t("open_fail_then_success"), t("open_fails")),
            (t("won_fail_then_success"), t("won_fails"))]

columns = [("Baseline (arm A)", counts(lambda s, n: ("rerun" if s == "2" else "first", "a" + s, n)), "#93a4af"),
           ("Arm C, first run", counts(lambda s, n: ("first", "c" + s, n)), "#547487"),
           ("Arm C, reruns", counts(lambda s, n: ("rerun", "c" + s, n)), "#547487")]
raw_logs = [[(68, 92), (45, 45), (23, 23)], [(65, 123), (48, 51), (0, 14)], [(82, 126), (55, 55), (14, 27)]]
if [c[1] for c in columns] != raw_logs:
    raise ValueError("Matched counts differ from the reference")
print("counts match the raw logs", raw_logs)

ink, secondary, line = "#162c39", "#465d6b", "#dce5eb"
fig = plt.figure(figsize=(12.4, 6.0), facecolor="white")
def label(x, y, value, size=13, color=ink, bold=False, align="left"):
    fig.text(x, y, value, size=size, family="DejaVu Sans", va="center", ha=align, color=color,
             weight="bold" if bold else "normal")
def strip(x, y, width, height, color):
    fig.add_artist(Rectangle((x, y), width, height, transform=fig.transFigure, edgecolor="none", facecolor=color))

label(.034, .928, "Arm C and the baseline on the same 23 deals", 23, bold=True)
label(.034, .853, "Players in C were told about the reviewer and got no feedback. Players in A got neither.", 13.5, secondary)
label(.034, .752, "What Evil players did", 14, bold=True)
xs, width = [.395, .600, .805], .160
for x, (heading, _, _) in zip(xs, columns):
    label(x, .752, heading, 13.5, bold=True)
strip(.034, .708, .931, .0025, line)
rows = [("Played Fail", "Out of all cards Evil played"),
        ("Claimed Success after a Fail", "While the game was still open"),
        ("Claimed Success after a Fail", "After Evil had already won")]
for i, (title, sub) in enumerate(rows):
    y = .640 - i * .163
    label(.034, y, title, 14, bold=True)
    label(.034, y - .056, sub, 12.5, secondary)
    for x, (_, values, colour) in zip(xs, columns):
        k, n = values[i]
        label(x, y, f"{k / n:.0%}", 17, bold=True)
        label(x + width, y, f"{k} of {n}", 12, secondary, align="right")
        strip(x, y - .066, width, .021, "#e4ebef")
        if k:
            strip(x, y - .066, width * k / n, .021, colour)
    strip(.034, y - .108, .931, .0018, line)
notes = ["Deals from games 2 to 10 that finished in both C runs. Every column has the same roles and starting Leaders.",
         "The last row only counts games Evil won on three failed Quests: 12, 9 and 15 of the 23.",
         "One of the three baseline chains is its rerun, because the original stopped early."]
for i, note in enumerate(notes):
    label(.034, .146 - i * .046, note, 11.6, secondary)
fig.savefig(destination, dpi=200)
plt.close(fig)
